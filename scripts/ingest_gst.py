"""
Ingestion script: GST documents (PDF/TXT) -> chunks -> embeddings -> FAISS index.

Run this OFFLINE, once, and again whenever you add or change documents.

Put this file in:   scripts/ingest_gst.py
Reads from:         data/gst_docs/   (PDFs + manifest.json)
Writes to:          data/index/      (faiss.index, docstore.json, meta.json)

Install:
    pip install pypdf sentence-transformers faiss-cpu numpy

Run (from the project root):
    python scripts/ingest_gst.py

manifest.json format (see manifest.example.json):
[
  {
    "file": "cbic_faq_56th_council_2025.pdf",
    "doc_id": "cbic_faq_56th",
    "title": "CBIC FAQs on 56th GST Council decisions",
    "source_url": "https://...",
    "accessed": "2026-10-14"
  }
]
"""
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import faiss
import numpy as np
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "data" / "gst_docs"
INDEX_DIR = ROOT / "data" / "index"
MANIFEST_PATH = DOCS_DIR / "manifest.json"

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "800"))      # characters
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "120"))  # characters
MIN_CHUNK_CHARS = 80


def clean_text(text: str) -> str:
    text = text.replace("\u00ad", "")              # soft hyphen
    text = re.sub(r"-\n(?=[a-z])", "", text)       # join words split across lines
    text = re.sub(r"\s*\n\s*", " ", text)          # newlines -> spaces
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


def chunk_text(text: str, size: int, overlap: int) -> list[str]:
    """Sentence-aware sliding window chunking."""
    sentences = re.split(r"(?<=[.?!])\s+", text)
    chunks, cur, cur_len = [], [], 0
    for s in sentences:
        if cur and cur_len + len(s) > size:
            chunks.append(" ".join(cur))
            tail, l = [], 0
            for t in reversed(cur):
                if l + len(t) > overlap:
                    break
                tail.insert(0, t)
                l += len(t) + 1
            cur, cur_len = tail, l
        cur.append(s)
        cur_len += len(s) + 1
    if cur:
        chunks.append(" ".join(cur))
    return [c for c in chunks if len(c) >= MIN_CHUNK_CHARS]


def read_pages(path: Path) -> list[tuple[int, str]]:
    """Return [(page_number, text), ...]."""
    if path.suffix.lower() == ".pdf":
        reader = PdfReader(str(path))
        pages = []
        for i, page in enumerate(reader.pages, start=1):
            pages.append((i, clean_text(page.extract_text() or "")))
        return pages
    if path.suffix.lower() in {".txt", ".md"}:
        return [(1, clean_text(path.read_text(encoding="utf-8", errors="ignore")))]
    raise ValueError(f"Unsupported file type: {path.suffix}")


SCHEDULE_RE = re.compile(r"SCHEDULE\s+([IVX]+)\s*[-\u2013\u2014]\s*(\d+(?:\.\d+)?\s*%)", re.IGNORECASE)


def split_by_schedule(text: str, current):
    """Split a page at 'Schedule II - 9%' style headings.

    Rate notifications are long tables where the RATE lives only in the heading
    above the table. Without it, a chunk like '1905 Pastry, cakes, biscuits ...'
    has no rate. We return [(label, segment_text), ...] so every chunk can carry
    its schedule heading. `current` is the heading carried over from earlier pages.
    """
    # Also stop the schedule label at the closing clause of a notification, so
    # the "comes into force..." text is not mislabeled with the last schedule.
    token_re = re.compile(
        SCHEDULE_RE.pattern + r"|(This notification shall come into force)", re.IGNORECASE
    )
    matches = list(token_re.finditer(text))
    if not matches:
        return [(current, text)], current
    segments = []
    if matches[0].start() > 0:
        segments.append((current, text[: matches[0].start()]))
    for i, m in enumerate(matches):
        if m.group(3):  # closing clause: no schedule applies from here on
            current = None
        else:
            current = f"Schedule {m.group(1).upper()} - {m.group(2).replace(' ', '')}"
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        segments.append((current, text[m.start():end]))
    return segments, current


def normalize_entry(entry: dict):
    """Accept common key names so a slightly different manifest still works."""
    fname = next(
        (entry[k] for k in ("file", "filename", "file_name", "path", "name") if entry.get(k)),
        None,
    )
    if not fname:
        return None
    fname = Path(fname).name
    stem = Path(fname).stem
    return {
        "file": fname,
        "doc_id": entry.get("doc_id") or entry.get("id") or stem,
        "title": entry.get("title") or stem.replace("_", " "),
        "source_url": entry.get("source_url") or entry.get("url") or "",
        "accessed": entry.get("accessed") or entry.get("date") or entry.get("downloaded") or "",
        # optional: text added in front of every chunk of this document
        "context_note": entry.get("context_note", ""),
        # optional: lowers this document's ranking (use for outdated/less reliable docs)
        "score_penalty": float(entry.get("score_penalty", 0)),
        # optional per-document chunk size (use small chunks for long item tables)
        "chunk_size": int(entry.get("chunk_size", CHUNK_SIZE)),
        "chunk_overlap": int(entry.get("chunk_overlap", CHUNK_OVERLAP)),
    }


def main():
    if not MANIFEST_PATH.exists():
        sys.exit(f"manifest.json not found at {MANIFEST_PATH}. See manifest.example.json.")

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if isinstance(manifest, dict):  # e.g. {"documents": [...]}
        manifest = next((v for v in manifest.values() if isinstance(v, list)), [])
    all_chunks = []

    for raw_entry in manifest:
        entry = normalize_entry(raw_entry) if isinstance(raw_entry, dict) else None
        if entry is None:
            print(f"[skip] manifest entry has no file name key: {raw_entry}")
            continue
        path = DOCS_DIR / entry["file"]
        if not path.exists():
            print(f"[skip] file not found: {path.name}")
            continue

        pages = read_pages(path)
        total_chars = sum(len(t) for _, t in pages)
        if total_chars < 500:
            print(f"[warn] {path.name}: almost no text extracted. Is it a scanned PDF? "
                  f"Use a text-based PDF instead.")
            continue

        n_before = len(all_chunks)
        current_schedule = None
        for page_no, page_text in pages:
            j = 0
            segments, current_schedule = split_by_schedule(page_text, current_schedule)
            for label, segment in segments:
                for chunk in chunk_text(segment, entry["chunk_size"], entry["chunk_overlap"]):
                    prefix = ""
                    if label:
                        prefix += f"[{label}] "
                    if entry["context_note"]:
                        prefix += f"({entry['context_note']}) "
                    all_chunks.append({
                        "chunk_id": f"{entry['doc_id']}_p{page_no}_c{j}",
                        "doc_id": entry["doc_id"],
                        "title": entry["title"],
                        "page": page_no,
                        "source_url": entry.get("source_url", ""),
                        "accessed": entry.get("accessed", ""),
                        "text": prefix + chunk,
                        "score_penalty": entry["score_penalty"],
                    })
                    j += 1
        print(f"[ok]   {path.name}: {len(pages)} pages -> {len(all_chunks) - n_before} chunks")

    if not all_chunks:
        sys.exit("No chunks created. Check your PDFs and manifest.")

    print(f"\nEmbedding {len(all_chunks)} chunks with {EMBEDDING_MODEL} ...")
    model = SentenceTransformer(EMBEDDING_MODEL)
    vectors = model.encode(
        [c["text"] for c in all_chunks],
        batch_size=32,
        normalize_embeddings=True,   # so inner product == cosine similarity
        show_progress_bar=True,
    ).astype("float32")

    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(INDEX_DIR / "faiss.index"))
    (INDEX_DIR / "docstore.json").write_text(
        json.dumps(all_chunks, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (INDEX_DIR / "meta.json").write_text(json.dumps({
        "embedding_model": EMBEDDING_MODEL,
        "num_chunks": len(all_chunks),
        "built_at": datetime.now(timezone.utc).isoformat(),
    }, indent=2), encoding="utf-8")

    print(f"\nDone. Index saved to {INDEX_DIR}")


if __name__ == "__main__":
    main()