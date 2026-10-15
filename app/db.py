import logging
import re
from typing import Any, Dict, List, Optional
import pymongo
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database
import mongomock

from app.config import get_settings

logger = logging.getLogger("gst_assistant.db")

_client: Optional[MongoClient] = None
_db: Optional[Database] = None
_is_mock: bool = False


def sanitize_input(value: Any) -> Any:
    """
    Defensive sanitization against NoSQL injection (Security Guide 4.2).
    Strips operators starting with '$' or containing dots in field keys.
    """
    if isinstance(value, str):
        # Strip potential operator prefix if accidentally injected
        return value.replace("$", "").strip()
    elif isinstance(value, dict):
        sanitized = {}
        for k, v in value.items():
            if str(k).startswith("$") or "." in str(k):
                logger.warning(f"Blocked NoSQL operator in key: {k}")
                continue
            sanitized[k] = sanitize_input(v)
        return sanitized
    elif isinstance(value, list):
        return [sanitize_input(v) for v in value]
    return value


def get_db() -> Database:
    """Returns the active MongoDB database instance, connecting if needed."""
    global _client, _db, _is_mock

    if _db is not None:
        return _db

    settings = get_settings()

    if settings.MONGODB_URI and not settings.MONGODB_URI.startswith("mongodb://fake") and "your_mongodb" not in settings.MONGODB_URI:
        try:
            logger.info("Connecting to MongoDB Atlas...")
            _client = MongoClient(
                settings.MONGODB_URI,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=5000,
                socketTimeoutMS=5000,
                appname="gst-inventory-ai"
            )
            # Verify connectivity
            _client.admin.command("ping")
            _db = _client[settings.DB_NAME]
            _is_mock = False
            logger.info(f"Successfully connected to MongoDB database '{settings.DB_NAME}'")
            return _db
        except Exception as e:
            logger.warning(f"Could not connect to MongoDB Atlas ({e}). Falling back to in-memory mongomock for local operation.")

    logger.info("Using in-memory mongomock database.")
    _client = mongomock.MongoClient()
    _db = _client[settings.DB_NAME]
    _is_mock = True
    return _db


def is_mock_db() -> bool:
    return _is_mock


def check_db_health() -> bool:
    """Health check for database connectivity."""
    try:
        db = get_db()
        # Test a lightweight read
        db.command("ping")
        return True
    except Exception as e:
        logger.error(f"DB health check failed: {e}")
        return False
