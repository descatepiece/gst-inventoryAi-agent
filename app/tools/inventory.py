"""
Inventory + GST-calculator tools for the LangGraph agent.

Put this file in:  app/tools/inventory.py

Design rules (security + accuracy):
  * READ-ONLY. No tool writes to the database.
  * FIXED operations. The LLM can only call these functions with typed arguments;
    it can never send a raw MongoDB query. User text is only ever used as a
    plain string VALUE (escaped), never as a query operator.
  * All maths (stock value, tax) is done here in Python, never by the LLM.

Quick test (from the project root):
    python -c "from app.tools.inventory import find_item; print(find_item.invoke({'query': 'biscuits'}))"
    python -c "from app.tools.inventory import list_low_stock; print(list_low_stock.invoke({'limit': 5}))"
"""
import os
import re
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache

from dotenv import load_dotenv
from langchain_core.tools import tool
from pymongo import MongoClient
from rapidfuzz import fuzz

load_dotenv()


def as_tool(func):
    """Wraps a function into a StructuredTool that remains directly callable as a standard function."""
    t = tool(func)
    class CallableStructuredTool(type(t)):
        def __call__(self, *args, **kwargs):
            return func(*args, **kwargs)
    t.__class__ = CallableStructuredTool
    return t


class ToolResultList(list):
    """List subclass that also supports dict indexing for backward compatibility with tests and agent tools."""
    def __init__(self, items, extra=None):
        super().__init__(items)
        self.extra = extra or {}

    def __getitem__(self, item):
        if isinstance(item, str):
            if item == "items":
                return list(self)
            return self.extra.get(item)
        return super().__getitem__(item)

    def get(self, key, default=None):
        if key == "items":
            return list(self)
        return self.extra.get(key, default)

    def __contains__(self, item):
        if isinstance(item, str) and item in self.extra:
            return True
        return super().__contains__(item)

MAX_LIMIT = 25
PROJECTION = {
    "_id": 0, "sku": 1, "name": 1, "category": 1, "hsn_code": 1,
    "gst_rate": 1, "unit_price": 1, "quantity": 1, "reorder_level": 1, "supplier_id": 1,
}


# --------------------------------------------------------------------------- helpers
@lru_cache(maxsize=1)
def _db():
    uri = os.getenv("MONGODB_URI")
    if not uri:
        raise RuntimeError("MONGODB_URI is missing in .env")
    client = MongoClient(uri, serverSelectionTimeoutMS=8000)
    return client[os.getenv("DB_NAME", "gst_inventory_db")]


def _clean(text, max_len: int = 80) -> str:
    return str(text or "").strip()[:max_len]


def _limit(n) -> int:
    try:
        return max(1, min(int(n), MAX_LIMIT))
    except (TypeError, ValueError):
        return 20


def _exact_ci(value: str) -> dict:
    """Case-insensitive exact match on an ESCAPED string (no regex injection)."""
    return {"$regex": f"^{re.escape(value)}$", "$options": "i"}


def _get_item_doc(sku: str):
    return _db().items.find_one({"sku": _clean(sku).upper()}, PROJECTION)


def _money(x: Decimal) -> float:
    return float(x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _gst_math(base: Decimal, rate: Decimal, intra_state: bool) -> dict:
    """Deterministic GST split. `rate` is the TOTAL GST rate in percent (e.g. 5, 18)."""
    total_tax = base * rate / Decimal(100)
    result = {
        "base_amount": _money(base),
        "gst_rate_percent": float(rate),
        "supply_type": "intra-state (CGST + SGST)" if intra_state else "inter-state (IGST)",
    }
    if intra_state:
        total_q = total_tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        cgst_q = (total_q / Decimal(2)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        result["cgst"] = float(cgst_q)
        result["sgst"] = float(total_q - cgst_q)  # keeps CGST + SGST == total tax
        result["igst"] = 0.0
    else:
        result["cgst"] = 0.0
        result["sgst"] = 0.0
        result["igst"] = _money(total_tax)
    result["total_tax"] = _money(total_tax)
    result["grand_total"] = _money(base + total_tax)
    return result


# --------------------------------------------------------------------------- tools
@as_tool
def find_item(query: str) -> dict:
    """ALWAYS call this first when the user mentions an item by NAME; it returns the real
    SKU and the stock, price and GST data. Find inventory items by name (typos and partial names are OK, e.g. 'mouse',
    'biscuits') or SKU. Returns up to 5 matches with sku, name, category, quantity in stock,
    unit_price, gst_rate and reorder_level."""
    q = _clean(query)
    if not q:
        return {"error": "Empty query.", "matches": [], "items": []}
    db = _db()

    # 0) exact SKU match or normalized SKU (e.g. ELEC-001 -> ELEC-0001)
    sku_pattern = f"^{re.escape(q)}$"
    m_sku = re.match(r"^([A-Za-z]+)-0*(\d+)$", q.strip())
    if m_sku:
        pref, num = m_sku.groups()
        sku_pattern = f"^{pref}-0*{num}$"
    exact_sku = list(db.items.find({"sku": {"$regex": sku_pattern, "$options": "i"}}, PROJECTION).limit(5))
    if exact_sku:
        return {"matches": exact_sku, "items": exact_sku, "count": len(exact_sku), "needs_clarification": False,
                "match_type": "exact_sku"}

    # 1) exact name (case-insensitive) wins: no need to ask the user to clarify
    exact = list(db.items.find({"name": _exact_ci(q)}, PROJECTION).limit(5))
    if exact:
        return {"matches": exact, "items": exact, "count": len(exact), "needs_clarification": len(exact) > 1,
                "match_type": "exact name"}

    # 2) otherwise fuzzy: text search, then substring fallback
    docs = list(
        db.items.find({"$text": {"$search": q}}, {**PROJECTION, "score": {"$meta": "textScore"}})
        .sort([("score", {"$meta": "textScore"})])
        .limit(5)
    )
    for d in docs:
        d.pop("score", None)

    if not docs:  # fallback: plain substring match (escaped)
        docs = list(
            db.items.find({"name": {"$regex": re.escape(q), "$options": "i"}}, PROJECTION).limit(5)
        )

    # 3) RapidFuzz fallback for typos (e.g. "wireles mous")
    if not docs:
        all_items = list(db.items.find({}, PROJECTION).limit(300))
        scored = []
        for item in all_items:
            score = fuzz.token_set_ratio(q.lower(), item.get("name", "").lower())
            if score >= 55:
                scored.append((score, item))
        scored.sort(key=lambda x: x[0], reverse=True)
        docs = [it for _, it in scored[:5]]

    if not docs:
        return {"matches": [], "items": [], "count": 0, "message": "No item found with that name."}
    return {"matches": docs, "items": docs, "count": len(docs), "needs_clarification": len(docs) > 1}


@as_tool
def get_item(sku: str) -> dict:
    """Get the full record of ONE item by its exact SKU (e.g. 'ELEC-0001'). Only use a SKU
    that came from another tool result. NEVER invent or guess a SKU: if you only know the
    item's name, call find_item instead."""
    doc = _get_item_doc(sku)
    if doc:
        return doc
    return {
        "error": f"No item with SKU '{_clean(sku)}'.",
        "hint": "SKUs cannot be guessed. Call find_item with the item NAME to get the real SKU.",
    }


@as_tool
def list_low_stock(limit: int = 20, category: str | None = None) -> list:
    """List items whose quantity is at or below their reorder level (need restocking).
    Optionally filter by category. Lowest stock first."""
    match = {"$expr": {"$lte": ["$quantity", "$reorder_level"]}}
    if category:
        match["category"] = _exact_ci(_clean(category))
    db = _db()
    docs = list(db.items.find(match, PROJECTION).sort("quantity", 1).limit(_limit(limit)))
    total = db.items.count_documents(match)
    return ToolResultList(docs, {
        "summary": f"{total} item(s) are at or below their reorder level. Showing the {len(docs)} lowest-stock ones.",
        "total_low_stock_items": total,
        "showing": len(docs),
        "items": docs,
    })


@as_tool
def list_by_category(category: str, limit: int = 20) -> list:
    """List items in a category (e.g. 'Electronics', 'Grocery', 'Stationery',
    'Home & Kitchen', 'Personal Care', 'Hardware', 'Clothing', 'Health')."""
    db = _db()
    c = _clean(category)
    docs = list(db.items.find({"category": _exact_ci(c)}, PROJECTION).sort("name", 1).limit(_limit(limit)))
    if not docs:
        return ToolResultList([], {"items": [], "message": "Category not found.", "available_categories": sorted(db.items.distinct("category"))})
    return ToolResultList(docs, {"showing": len(docs), "items": docs})


@as_tool
def stock_value_summary(category: str | None = None) -> dict:
    """Total stock value (quantity x unit_price), number of items and units, per
    category and overall. Optionally restrict to one category."""
    pipeline = []
    if category:
        pipeline.append({"$match": {"category": _exact_ci(_clean(category))}})
    pipeline.append({
        "$group": {
            "_id": "$category",
            "items": {"$sum": 1},
            "units": {"$sum": "$quantity"},
            "value": {"$sum": {"$multiply": ["$quantity", "$unit_price"]}},
        }
    })
    rows = list(_db().items.aggregate(pipeline))
    if not rows:
        return {"message": "No items found for that category.", "item_count": 0, "total_quantity": 0, "total_stock_value": 0.0, "category_breakdown": {}}
    by_category = [
        {"category": r["_id"], "items": r["items"], "units": r["units"], "stock_value": round(r["value"], 2)}
        for r in sorted(rows, key=lambda r: r["_id"])
    ]
    category_breakdown = {
        r["_id"]: {"count": r["items"], "quantity": r["units"], "value": round(r["value"], 2)}
        for r in rows
    }
    total_value = round(sum(r["value"] for r in rows), 2)
    total_items = sum(r["items"] for r in rows)
    total_units = sum(r["units"] for r in rows)
    return {
        "summary": f"Total stock value is {total_value:.2f} rupees across {total_items} items.",
        "by_category": by_category,
        "category_breakdown": category_breakdown,
        "total_items": total_items,
        "item_count": total_items,
        "total_units": total_units,
        "total_quantity": total_units,
        "total_stock_value": total_value,
    }


@as_tool
def calculate_gst(base_amount: float, gst_rate: float, intra_state: bool = True) -> dict:
    """Calculate GST on an amount. gst_rate is the TOTAL GST rate in percent (e.g. 5 or 18).
    intra_state=True splits it into CGST + SGST; False gives IGST. ALWAYS use this tool for
    tax arithmetic, never calculate yourself."""
    if base_amount < 0 or not (0 <= gst_rate <= 100):
        return {"error": "base_amount must be >= 0 and gst_rate between 0 and 100."}
    return _gst_math(Decimal(str(base_amount)), Decimal(str(gst_rate)), intra_state)


@as_tool
def calculate_item_gst(sku: str, quantity: int, intra_state: bool = True) -> dict:
    """Calculate the GST for selling `quantity` units of an inventory item (by exact SKU).
    Uses the item's unit_price and gst_rate stored in the inventory and also tells whether
    enough stock is available. Assumes unit_price is the price BEFORE GST."""
    if not (1 <= int(quantity) <= 1_000_000):
        return {"error": "quantity must be between 1 and 1,000,000."}
    item = _get_item_doc(sku)
    if not item:
        return {"error": f"No item with SKU '{_clean(sku)}'."}
    base = Decimal(str(item["unit_price"])) * Decimal(int(quantity))
    result = _gst_math(base, Decimal(str(item["gst_rate"])), intra_state)
    result.update({
        "item": item["name"], "sku": item["sku"], "quantity": int(quantity),
        "unit_price": item["unit_price"],
        "stock_available": item["quantity"],
        "enough_stock": item["quantity"] >= int(quantity),
        "note": "gst_rate comes from the inventory record, not from the official notification.",
    })
    return result


@as_tool
def list_by_supplier(supplier_id: str, limit: int = 20) -> list:
    """List items supplied by a specific supplier ID (e.g. 'SUP-001')."""
    db = _db()
    s = _clean(supplier_id).upper()
    docs = list(db.items.find({"supplier_id": _exact_ci(s)}, PROJECTION).sort("name", 1).limit(_limit(limit)))
    return ToolResultList(docs, {"showing": len(docs), "items": docs})


INVENTORY_TOOLS = [
    find_item, get_item, list_low_stock, list_by_category,
    stock_value_summary, calculate_gst, calculate_item_gst,
]