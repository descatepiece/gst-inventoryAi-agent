"""
GST RAG retrieval module (v2: hybrid search + reranking).

Put this file in:  app/tools/gst_rag.py

Pipeline per question:
  1. Dense search (embeddings, FAISS)      -> good at meaning
  2. Keyword search (BM25)                 -> good at exact words like "biscuits", "1905"
  3. Fuse both rankings (Reciprocal Rank Fusion)
  4. Cross-encoder reranker scores the top candidates against the question
  5. Keep only chunks above a relevance threshold; otherwise report "not found"

Install:
    pip install rank-bm25 sentence-transformers faiss-cpu

Quick test from the project root:
    python -m app.tools.gst_rag "Can a composition dealer issue a tax invoice?"

Exposes:
    search_gst(query, k, min_score) -> {"found": bool, "chunks": [...]}
    format_context(chunks)          -> text block for the LLM
    citations_from(chunks)          -> citation dicts for the API/UI
    gst_rules_search                -> LangChain tool for the LangGraph agent
"""
import json
import logging
import os
import re
import sys
from functools import lru_cache
from pathlib import Path

import faiss
import numpy as np
from rank_bm25 import BM25Okapi

logger = logging.getLogger("gst_assistant.rag")

ROOT = Path(__file__).resolve().parents[2]
INDEX_DIR = ROOT / "data" / "index"

RERANK_MODEL = os.getenv("RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
ENABLE_RERANKER = os.getenv("ENABLE_RERANKER", "false").lower() in ("true", "1")

# Reranker score cut-off. Irrelevant chunks usually score clearly negative,
# relevant ones around/above 0. This is a STARTING POINT: tune it with your
# evaluation questions (raise it if bot answers when it should say "not found",
# lower it if it says "not found" too often).
DEFAULT_MIN_SCORE = float(os.getenv("GST_MIN_SCORE", "0.0"))

POOL = 30         # candidates taken from each of dense and keyword search
CANDIDATES = 15   # fused candidates sent to the reranker


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


@lru_cache(maxsize=1)
def _load():
    if not (INDEX_DIR / "faiss.index").exists():
        raise FileNotFoundError("FAISS index not found. Run: python scripts/ingest_gst.py")
    
    # Restrict PyTorch threads to 1 to reduce memory footprint on Render 512MB tier
    try:
        import torch
        torch.set_num_threads(1)
        if hasattr(torch, "set_num_interop_threads"):
            torch.set_num_interop_threads(1)
    except Exception:
        pass

    index = faiss.read_index(str(INDEX_DIR / "faiss.index"))
    docstore = json.loads((INDEX_DIR / "docstore.json").read_text(encoding="utf-8"))
    meta = json.loads((INDEX_DIR / "meta.json").read_text(encoding="utf-8"))

    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(meta["embedding_model"])  # same model as ingestion
    bm25 = BM25Okapi([_tokenize(c["text"]) for c in docstore])

    reranker = None
    if ENABLE_RERANKER and RERANK_MODEL:
        try:
            from sentence_transformers import CrossEncoder
            reranker = CrossEncoder(RERANK_MODEL)
        except Exception as e:
            print(f"[warn] reranker unavailable ({e}); using embedding scores only.", file=sys.stderr)
            reranker = None

    return index, docstore, model, bm25, reranker


def load_knowledge_base():
    """Preloads the FAISS index and embedding model."""
    try:
        return _load()
    except Exception as e:
        print(f"[warn] Failed to load knowledge base: {e}", file=sys.stderr)
        return None


def check_rag_health() -> bool:
    """Checks whether the FAISS index and docstore exist and are loadable."""
    return (INDEX_DIR / "faiss.index").exists() and (INDEX_DIR / "docstore.json").exists()


def search_gst_knowledge(query: str, top_k: int = 4) -> list[dict]:
    """Compatibility wrapper returning list of chunk dicts with doc_title, section, page, excerpt, url."""
    res = search_gst(query, k=top_k)
    chunks = res.get("chunks", [])
    output = []
    for c in chunks:
        output.append({
            "doc_title": c.get("title", "Official GST Document"),
            "section": c.get("section", f"Page {c.get('page', 1)}"),
            "page": c.get("page", 1),
            "excerpt": c.get("text", "")[:300],
            "full_text": c.get("text", ""),
            "url": c.get("source_url", "")
        })
    return output


def search_gst(query: str, k: int = 4, min_score: float = DEFAULT_MIN_SCORE, debug: bool = False) -> dict:
    try:
        index, docstore, model, bm25, reranker = _load()
    except Exception as e:
        logger.warning(f"Knowledge base not available ({e}). Returning empty results.")
        return {"found": False, "chunks": [], "debug": []}
    pool = min(POOL, len(docstore))

    # 1. dense
    q = model.encode([query], normalize_embeddings=True).astype("float32")
    _, dense_ids_arr = index.search(q, pool)
    dense_ids = [int(i) for i in dense_ids_arr[0] if i >= 0]

    # 2. keyword
    bm_scores = bm25.get_scores(_tokenize(query))
    bm_ids = [int(i) for i in np.argsort(bm_scores)[::-1][:pool] if bm_scores[i] > 0]

    # 3. fuse (Reciprocal Rank Fusion)
    fused: dict[int, float] = {}
    for ranking in (dense_ids, bm_ids):
        for rank, i in enumerate(ranking):
            fused[i] = fused.get(i, 0.0) + 1.0 / (60 + rank + 1)
    candidates = sorted(fused, key=fused.get, reverse=True)[:CANDIDATES]
    if not candidates:
        return {"found": False, "chunks": []}

    # 4. rerank
    if reranker is not None:
        raw = reranker.predict([(query, docstore[i]["text"]) for i in candidates])
        scored = [(float(s) - docstore[i].get("score_penalty", 0.0), i)
                  for s, i in zip(raw, candidates)]
        threshold = min_score
    else:
        scored = [
            (float(np.dot(index.reconstruct(i), q[0])) - 0.05 * docstore[i].get("score_penalty", 0.0), i)
            for i in candidates
        ]
        threshold = min_score

    scored.sort(reverse=True)
    debug_list = [(round(s, 3), docstore[i]["chunk_id"]) for s, i in scored[:10]] if debug else []

    # 5. threshold
    chunks = []
    for score, i in scored[:k]:
        if score < threshold:
            continue
        c = dict(docstore[i])
        c["score"] = round(score, 3)
        chunks.append(c)
    return {"found": bool(chunks), "chunks": chunks, "debug": debug_list}


def format_context(chunks: list[dict]) -> str:
    """Context block for the LLM, each chunk tagged with its id."""
    return "\n\n".join(
        f"[{c['chunk_id']}] ({c['title']}, page {c['page']})\n{c['text']}" for c in chunks
    )


def citations_from(chunks: list[dict]) -> list[dict]:
    """Citation objects to return from the API and render under the answer."""
    return [
        {
            "chunk_id": c["chunk_id"],
            "doc_title": c["title"],
            "page": c["page"],
            "excerpt": c["text"][:240] + ("..." if len(c["text"]) > 240 else ""),
            "url": c["source_url"],
            "accessed": c["accessed"],
        }
        for c in chunks
    ]


# ---- LangChain tool for the LangGraph agent --------------------------------
try:
    from langchain_core.tools import tool

    @tool
    def gst_rules_search(query: str) -> str:
        """Search official GST documents (FAQs, rate notifications, rules) for GST
        rules, invoicing, input tax credit, registration, composition scheme and
        effective dates. Returns source passages with chunk ids. For the GST rate of
        a specific item in the inventory, use the inventory database tool instead."""
        result = search_gst(query)
        if not result["found"]:
            return "NO_RELEVANT_DOCUMENTS_FOUND"
        return format_context(result["chunks"])
except ImportError:
    pass


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--debug"]
    debug = "--debug" in sys.argv
    q = " ".join(args) or "What is input tax credit?"
    res = search_gst(q, debug=debug)
    if debug:
        print("\nTop candidates (score, chunk_id), including ones BELOW the threshold:")
        for s, cid in res.get("debug", []):
            print(f"  {s:8.3f}  {cid}")
    if not res["found"]:
        print("No relevant documents found (below threshold).")
    for c in res["chunks"]:
        print(f"\n--- {c['chunk_id']}  score={c['score']}  ({c['title']}, p.{c['page']})")
        print(c["text"][:500])