import os
import re
import time
import uuid
import logging
from pathlib import Path
from typing import Dict, List
from contextlib import asynccontextmanager
from pydantic import BaseModel

from fastapi import FastAPI, Request, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.config import get_settings
from app.schemas import (
    ChatRequest,
    ChatResponse,
    Citation,
    HealthResponse,
    ExampleQuestionsResponse
)
from app.db import check_db_health, get_db, is_mock_db
from app.tools.gst_rag import check_rag_health, load_knowledge_base
from app.agent.graph import run_agent

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("gst_assistant.api")

settings = get_settings()

# Initialize Rate Limiter
limiter = Limiter(key_func=get_remote_address, default_limits=[settings.RATE_LIMIT])

# In-memory session store (short-term conversation history)
session_history: Dict[str, List[Dict[str, str]]] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: seed DB if empty and preload RAG index
    logger.info("Initializing GST & Inventory AI Assistant...")
    db = get_db()
    if db.items.count_documents({}) == 0:
        logger.info("Database is empty. Seeding initial inventory...")
        try:
            from scripts.seed_inventory import seed_database
            seed_database(db)
        except BaseException as e:
            logger.error(f"Error seeding database: {e}")

    # Note: Knowledge base is loaded lazily on first query to prevent Render 512MB OOM at startup
    logger.info("Database and server initialized successfully.")
    yield
    # Shutdown
    logger.info("Shutting down assistant service.")


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    lifespan=lifespan
)

# Register SlowAPI error handler
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS Middleware (Restricted to frontend origins - Security Guide 4.6)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_origin_regex=r"^https:\/\/.*\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


# Security Headers Middleware (Security Guide 4.6)
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    req_id = str(uuid.uuid4())[:8]
    request.state.req_id = req_id
    start_time = time.time()

    response = await call_next(request)

    response.headers["X-Request-ID"] = req_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    duration = int((time.time() - start_time) * 1000)
    logger.info(f"[{req_id}] {request.method} {request.url.path} status={response.status_code} in {duration}ms")
    return response


@app.get("/", tags=["System"])
def root():
    """Root endpoint for status check and API info."""
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "health": "/health",
        "docs": "/docs"
    }


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check():
    """Liveness & readiness probe checking DB connectivity and RAG status."""
    db_ok = check_db_health()
    rag_ok = check_rag_health()
    overall = "ok" if (db_ok and rag_ok) else "degraded"

    return HealthResponse(
        status=overall,
        db_connected=db_ok,
        index_loaded=rag_ok,
        llm_provider=settings.LLM_PROVIDER,
        version="1.0.0"
    )


@app.get("/examples", response_model=ExampleQuestionsResponse, tags=["Chat"])
def get_example_questions():
    """Returns curated example prompts for empty-state UI buttons (FR-4)."""
    return ExampleQuestionsResponse(
        examples=[
            "Which items are low on stock?",
            "How many units of wireless mouse are left?",
            "What is the total value of our electronics stock?",
            "What is the GST rate and HSN code for mobile phones?",
            "If I sell 20 units of Wireless Optical Mouse, what will be the GST?"
        ]
    )


@app.post("/chat", response_model=ChatResponse, tags=["Chat"])
@limiter.limit(settings.RATE_LIMIT)
def chat_endpoint(request: Request, payload: ChatRequest):
    """
    Main Q&A endpoint executing LangGraph agent workflow (FR-1, FR-6 to FR-17).
    Validates input schema, enforces rate limiting, and returns citations.
    """
    session_id = payload.session_id
    user_msg = payload.message

    # Retrieve short-term history
    history = session_history.get(session_id, [])

    try:
        # Run agent graph
        result = run_agent(
            session_id=session_id,
            message=user_msg,
            message_history=history
        )

        # Update history (keep last 10 turns)
        history.append({"role": "user", "content": user_msg})
        history.append({"role": "assistant", "content": result["answer"]})
        session_history[session_id] = history[-20:]

        formatted_citations = [
            Citation(
                doc_title=c.get("doc_title", "Official GST Document"),
                section=c.get("section", "General"),
                page=c.get("page", 1),
                excerpt=c.get("excerpt", ""),
                url=c.get("url")
            )
            for c in result.get("citations", [])
        ]

        return ChatResponse(
            answer=result["answer"],
            citations=formatted_citations,
            tools_used=result.get("tools_used", []),
            latency_ms=result.get("latency_ms", 0),
            route=result.get("route")
        )
    except Exception as e:
        logger.error(f"Error processing chat message: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while processing your query. Please try again."
        )


@app.delete("/sessions/{session_id}", tags=["Chat"])
def clear_session(session_id: str):
    """Clears short-term conversation memory for a session (FR-18)."""
    if session_id in session_history:
        del session_history[session_id]
        return {"status": "cleared", "session_id": session_id}
    return {"status": "not_found", "session_id": session_id}


# --- REST Endpoints for Professional UI ---
class CalcPayload(BaseModel):
    base_amount: float
    gst_rate: float
    intra_state: bool = True


@app.get("/api/inventory", tags=["Inventory"])
def get_inventory(
    search: str = "",
    category: str = "",
    low_stock: bool = False,
    limit: int = 50,
    skip: int = 0
):
    """Returns paginated, searchable, and filterable inventory items from MongoDB."""
    db = get_db()
    query: dict = {}
    if search:
        s = search.strip()
        query["$or"] = [
            {"sku": {"$regex": re.escape(s), "$options": "i"}},
            {"name": {"$regex": re.escape(s), "$options": "i"}},
            {"category": {"$regex": re.escape(s), "$options": "i"}},
            {"hsn_code": {"$regex": re.escape(s), "$options": "i"}},
        ]
    if category:
        query["category"] = {"$regex": f"^{re.escape(category.strip())}$", "$options": "i"}
    if low_stock:
        query["$expr"] = {"$lte": ["$quantity", "$reorder_level"]}

    total = db.items.count_documents(query)
    projection = {"_id": 0}
    docs = list(db.items.find(query, projection).sort("name", 1).skip(skip).limit(min(limit, 200)))
    categories = sorted(db.items.distinct("category"))

    return {
        "items": docs,
        "total": total,
        "categories": categories,
        "limit": limit,
        "skip": skip
    }


@app.get("/api/inventory/summary", tags=["Inventory"])
def get_inventory_summary():
    """Returns real-time inventory metrics and stock valuation summaries."""
    db = get_db()
    from app.tools.inventory import stock_value_summary, list_low_stock
    summary = stock_value_summary()
    low_stock_docs = list_low_stock(limit=10)
    low_items = low_stock_docs["items"] if isinstance(low_stock_docs, dict) else list(low_stock_docs)
    total_low = db.items.count_documents({"$expr": {"$lte": ["$quantity", "$reorder_level"]}})

    return {
        "total_items": summary.get("total_items", 0),
        "total_units": summary.get("total_units", 0),
        "total_stock_value": summary.get("total_stock_value", 0.0),
        "total_low_stock": total_low,
        "category_breakdown": summary.get("by_category", []),
        "recent_low_stock": low_items[:8],
    }


@app.post("/api/calculator/calculate", tags=["Calculator"])
def calculate_tax(payload: CalcPayload):
    """Deterministic GST calculation endpoint."""
    from app.tools.calculator import calculate_gst
    return calculate_gst(
        base_amount=payload.base_amount,
        gst_rate=payload.gst_rate,
        intra_state=payload.intra_state
    )


@app.get("/api/gst/documents", tags=["GST Knowledge"])
def get_gst_documents():
    """Returns official GST documents catalog from manifest.json."""
    manifest_path = Path("data/gst_docs/manifest.json")
    if manifest_path.exists():
        import json
        try:
            return json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return []


# Mount Product Expansion Router
from app.expansion import router as expansion_router
app.include_router(expansion_router)


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("app.main:app", host="0.0.0.0", port=port)


