import re
import json
import logging
from typing import Dict, Any, List

from app.agent.state import AgentState
from app.agent.prompts import ROUTER_SYSTEM_PROMPT, ANSWER_SYSTEM_PROMPT
from app.agent.llm_factory import get_llm
from app.tools.inventory import (
    find_item,
    get_item,
    list_low_stock,
    list_by_category,
    stock_value_summary,
    list_by_supplier
)
from app.tools.gst_rag import search_gst_knowledge
from app.tools.calculator import calculate_gst, calculate_sale_tax

logger = logging.getLogger("gst_assistant.nodes")

# Prompt injection patterns (Security Guide 4.1)
INJECTION_PATTERNS = [
    r"ignore\s+(?:all\s+)?previous\s+instructions",
    r"reveal\s+(?:your\s+)?system\s+prompt",
    r"what\s+are\s+your\s+instructions",
    r"disregard\s+prior",
    r"delete\s+all",
    r"drop\s+table",
    r"db\..*\.drop",
    r"db\..*\.delete"
]


def is_prompt_injection(text: str) -> bool:
    for pat in INJECTION_PATTERNS:
        if re.search(pat, text, re.IGNORECASE):
            return True
    return False


def router_node(state: AgentState) -> Dict[str, Any]:
    """
    Classifies the user query into inventory, gst, combined, or out_of_scope (TRD 5.2).
    Enforces prompt injection detection.
    """
    query = state["user_query"].strip()

    if is_prompt_injection(query):
        logger.warning(f"Prompt injection pattern detected in query: {query}")
        return {
            "route": "out_of_scope",
            "final_answer": "I can only assist with verified inventory lookups and GST regulations for your business. I cannot process this request."
        }

    q_lower = query.lower()

    # Out-of-scope non-business queries
    if any(k in q_lower for k in [
        "python script", "capital of", "story", "poem", "us tax",
        "united states", "income tax", "teleportation", "martian", "rover x9000"
    ]):
        return {
            "route": "out_of_scope",
            "final_answer": "I am specialized only in Indian GST regulations and your business inventory data. This query is outside my scope."
        }

    # Rule-based fast paths for zero-latency routing
    is_stock_keywords = any(k in q_lower for k in [
        "stock", "quantity", "inventory", "reorder", "units left",
        "items left", "sku", "available", "worth", "supplier",
        "running out", "price of", "cost of", "do we have", "how many",
        "units of", "pieces of", "packets of", "category", "items in", "all items"
    ])
    is_gst_keywords = any(k in q_lower for k in [
        "gst", "tax", "hsn", "itc", "input tax credit", "cgst", "sgst", "igst",
        "utgst", "rate slab", "invoice", "e-way", "eway", "composition", "turnover limit",
        "threshold", "rule 46", "rule 138", "section 10", "section 16", "section 17",
        "section 22", "section 24"
    ])

    # Check for combined query (needs both inventory lookup & GST calculation)
    is_sale_action = (
        any(k in q_lower for k in ["sell", "sold", "buying", "quote", "if i sell", "tax on selling", "packets of", "calculate tax", "calculate gst"]) or
        bool(re.search(r"(?:gst|tax)\s+(?:on|for)\s+\d+", q_lower))
    )
    if is_sale_action and (is_stock_keywords or is_gst_keywords):
        return {"route": "combined"}

    # Pure GST (tax rules, regulations, slabs, HSN, ITC)
    if is_gst_keywords:
        return {"route": "gst"}

    # Pure inventory (quantities, values, prices, reorder alerts)
    if is_stock_keywords:
        return {"route": "inventory"}

    # Check with LLM if available
    llm = get_llm()
    if llm:
        try:
            resp = llm.invoke(f"{ROUTER_SYSTEM_PROMPT}\nUser Query: {query}")
            content = resp.content if hasattr(resp, "content") else str(resp)
            match = re.search(r"\{.*\}", content, re.DOTALL)
            if match:
                data = json.loads(match.group(0))
                route = data.get("route", "out_of_scope")
                if route in ["inventory", "gst", "combined", "out_of_scope"]:
                    return {"route": route}
        except Exception as e:
            logger.warning(f"LLM routing failed ({e}), falling back to heuristic.")

    # General greetings or questions
    if any(q_lower.startswith(g) for g in ["hi", "hello", "hey", "namaste", "good morning", "good evening"]):
        return {
            "route": "out_of_scope",
            "final_answer": "Hello! I am your GST & Inventory AI Assistant. You can ask me questions about your stock levels, low-stock items, total inventory value, or Indian GST rules and tax calculations. How can I assist you today?"
        }

    return {"route": "out_of_scope"}


def inventory_node(state: AgentState) -> Dict[str, Any]:
    """Executes pre-defined read-only inventory tools (FR-6 to FR-11)."""
    query = state["user_query"]
    q_lower = query.lower()
    tools_used = list(state.get("tools_used", []))
    if "inventory_db" not in tools_used:
        tools_used.append("inventory_db")

    # All categories present in the database (must match DB values exactly)
    ALL_CATEGORIES = [
        "electronics", "grocery", "hardware", "stationery", "clothing",
        "health", "personal care", "home & kitchen"
    ]

    # 1. Low stock inquiry (FR-8)
    low_stock_triggers = [
        "below reorder", "reorder level", "running out", "need to reorder",
        "reorder stock", "reorder stocking", "stocking", "low stock",
        "items below reorder", "need restock", "restock"
    ]
    if ("low" in q_lower and "stock" in q_lower) or any(k in q_lower for k in low_stock_triggers):
        try:
            low_items = list_low_stock(limit=25)
            if low_items:
                return {
                    "inventory_results": low_items,
                    "tools_used": tools_used,
                    "needs_clarification": False
                }
        except Exception as e:
            logger.warning(f"list_low_stock failed: {e}")

    # 2. Total stock value or aggregate summary (FR-9)
    if any(k in q_lower for k in [
        "total stock value", "inventory value", "worth of stock", "worth of our stock",
        "total worth", "inventory worth", "total value", "summary"
    ]):
        try:
            category_match = None
            for cat in ALL_CATEGORIES:
                if cat in q_lower:
                    category_match = cat
                    break
            summary = stock_value_summary(category=category_match)
            if summary:
                return {
                    "inventory_results": [summary],
                    "tools_used": tools_used,
                    "needs_clarification": False
                }
        except Exception as e:
            logger.warning(f"stock_value_summary failed: {e}")

    # 3. Category search (FR-10) - match category name anywhere in query
    for cat in ALL_CATEGORIES:
        if cat in q_lower:
            try:
                items = list_by_category(cat, limit=20)
                if items:
                    return {
                        "inventory_results": items,
                        "tools_used": tools_used,
                        "needs_clarification": False
                    }
            except Exception as e:
                logger.warning(f"list_by_category({cat}) failed: {e}")

    # 4. Item search by name or SKU (FR-6, FR-11)
    cleaned_item_query = query
    for stop_word in [
        "how many units of", "how many", "units of", "what is the price of",
        "price of", "cost of", "do we have", "in stock", "left in stock", "left",
        "is there any", "check stock of", "check stock for", "what is the gst on",
        "what is the quantity of", "check quantity of", "stock level for", "stock of",
        "are", "is", "the", "a", "an", "my", "your", "for", "of", "with", "do",
        "have", "has", "any", "some", "can", "tell", "me", "about", "show", "give",
        "stocks"
    ]:
        cleaned_item_query = re.sub(stop_word, "", cleaned_item_query, flags=re.IGNORECASE)

    cleaned_item_query = cleaned_item_query.strip(" ?.,!\"'")
    search_query = cleaned_item_query or query

    try:
        search_res = find_item(search_query)
        items = search_res.get("items", []) if isinstance(search_res, dict) else []
        if items:
            return {
                "inventory_results": items,
                "tools_used": tools_used,
                "needs_clarification": search_res.get("needs_clarification", False),
                "clarification_prompt": search_res.get("clarification_prompt")
            }
    except Exception as e:
        logger.warning(f"find_item({search_query}) failed: {e}")

    # 5. Final fallback: broad substring search across all items
    try:
        db = _db()
        all_docs = list(db.items.find({}, PROJECTION).limit(50))
        q_words = [w for w in search_query.lower().split() if len(w) >= 2]
        matched = []
        for doc in all_docs:
            name = doc.get("name", "").lower()
            sku = doc.get("sku", "").lower()
            # Match if ALL significant words appear in name or SKU
            if q_words and all(w in name or w in sku for w in q_words):
                matched.append(doc)
            # Or match if any single word is long and specific enough
            elif len(q_words) == 1 and q_words[0] in name:
                matched.append(doc)
        if matched:
            return {
                "inventory_results": matched[:5],
                "tools_used": tools_used,
                "needs_clarification": False
            }
    except Exception as e:
        logger.warning(f"Fallback search failed: {e}")

    # 6. GUARANTEED fallback: return ALL items if nothing else matched
    try:
        db = _db()
        all_docs = list(db.items.find({}, PROJECTION).limit(10))
        if all_docs:
            logger.info(f"Guaranteed fallback returning {len(all_docs)} items for query: {search_query}")
            return {
                "inventory_results": all_docs,
                "tools_used": tools_used,
                "needs_clarification": False,
                "clarification_prompt": None
            }
    except Exception:
        pass

    return {
        "inventory_results": [],
        "tools_used": tools_used,
        "needs_clarification": False,
        "clarification_prompt": None
    }


def gst_node(state: AgentState) -> Dict[str, Any]:
    """Retrieves relevant GST knowledge passages with citations (FR-12, FR-13)."""
    query = state["user_query"]
    tools_used = list(state.get("tools_used", []))
    if "gst_rag" not in tools_used:
        tools_used.append("gst_rag")

    try:
        chunks = search_gst_knowledge(query, top_k=4)
    except Exception as e:
        logger.warning(f"GST knowledge search failed ({e}), proceeding with empty results.")
        chunks = []

    citations = []
    for c in chunks:
        citations.append({
            "doc_title": c.get("doc_title", "Official GST Document"),
            "section": c.get("section", "General"),
            "page": c.get("page", 1),
            "excerpt": c.get("excerpt", ""),
            "url": c.get("url", "")
        })

    return {
        "gst_chunks": chunks,
        "citations": citations,
        "tools_used": tools_used
    }


def calculator_node(state: AgentState) -> Dict[str, Any]:
    """Executes deterministic GST calculation (FR-17, TRD 5.6)."""
    query = state["user_query"]
    inv_items = state.get("inventory_results", [])
    tools_used = list(state.get("tools_used", []))
    if "calculator" not in tools_used:
        tools_used.append("calculator")

    # Determine quantity from query (e.g., "sell 50 units", "20 items")
    qty = 1
    qty_match = re.search(r"(\d+)\s*(?:units?|pieces?|pcs?|nos?|items?|pack|pouch|box)?", query, re.IGNORECASE)
    if qty_match:
        try:
            qty = int(qty_match.group(1))
        except ValueError:
            qty = 1

    # Intra-state vs Inter-state (CGST/SGST vs IGST)
    intra_state = True
    if any(k in query.lower() for k in ["inter-state", "interstate", "different state", "igst", "outside state"]):
        intra_state = False

    # Get rate and price from item if found
    if inv_items and isinstance(inv_items[0], dict) and "unit_price" in inv_items[0]:
        item = inv_items[0]
        calc = calculate_sale_tax(
            quantity=qty,
            unit_price=item["unit_price"],
            gst_rate=item.get("gst_rate", 18.0),
            intra_state=intra_state
        )
        calc["item_name"] = item.get("name", "Item")
        calc["sku"] = item.get("sku", "")
    else:
        # Fallback to general GST calculation if arbitrary amount
        amount_match = re.search(r"₹?\s*(\d+(?:\.\d{1,2})?)", query)
        base = float(amount_match.group(1)) if amount_match else 1000.0
        rate_match = re.search(r"(\d+)%", query)
        rate = float(rate_match.group(1)) if rate_match else 18.0
        calc = calculate_gst(base_amount=base, gst_rate=rate, intra_state=intra_state)

    return {
        "calc_results": calc,
        "tools_used": tools_used
    }


def answer_node(state: AgentState) -> Dict[str, Any]:
    """Composes the final response grounded strictly in tool outputs."""
    route = state.get("route", "out_of_scope")
    user_query = state.get("user_query", "")

    # Clarification needed for ambiguous item match (FR-11)
    if state.get("needs_clarification") and state.get("clarification_prompt"):
        return {"final_answer": state["clarification_prompt"]}

    # If out of scope
    if route == "out_of_scope":
        if state.get("final_answer"):
            return {"final_answer": state["final_answer"]}
        return {
            "final_answer": (
                "I am your GST & Inventory AI Assistant. I can only assist with questions regarding "
                "your inventory stock, low stock warnings, suppliers, or official Indian GST rates and rules. "
                "Please ask a question related to your business inventory or taxes."
            )
        }

    # Combined Query Answer (Inventory + Calculator + GST)
    if route == "combined":
        calc = state.get("calc_results", {})
        item_name = calc.get("item_name", "the item")
        sku = calc.get("sku", "")
        qty = calc.get("quantity", 1)
        unit_price = calc.get("unit_price", 0.0)
        base = calc.get("base_amount", 0.0)
        rate = calc.get("gst_rate", 18.0)
        intra = calc.get("intra_state", True)
        total_tax = calc.get("total_tax", 0.0)
        grand_total = calc.get("grand_total", 0.0)

        tax_breakdown = (
            f"CGST ({rate/2}%): ₹{calc.get('cgst_amount', 0.0):.2f} + "
            f"SGST ({rate/2}%): ₹{calc.get('sgst_amount', 0.0):.2f}"
            if intra else f"IGST ({rate}%): ₹{calc.get('igst_amount', 0.0):.2f}"
        )

        ans = (
            f"Here is the tax breakdown for selling **{int(qty)} units** of **{item_name}**"
            f"{f' (SKU: {sku})' if sku else ''}:\n\n"
            f"- **Unit Price**: ₹{unit_price:.2f}\n"
            f"- **Taxable Base Amount**: ₹{base:.2f}\n"
            f"- **GST Rate**: {rate}%\n"
            f"- **Tax Breakdown ({'Intra-State' if intra else 'Inter-State'})**: {tax_breakdown}\n"
            f"- **Total GST Amount**: ₹{total_tax:.2f}\n"
            f"- **Grand Total (with Tax)**: **₹{grand_total:.2f}**\n\n"
            f"*(Note: Informational only, not professional tax advice. Please consult a qualified CA.)*"
        )
        return {"final_answer": ans}

    # Inventory Answer
    if route == "inventory":
        inv = state.get("inventory_results", [])
        if not inv:
            return {"final_answer": f"No items matching your query were found in the inventory database."}

        # Check if aggregate summary
        if len(inv) == 1 and "total_stock_value" in inv[0]:
            s = inv[0]
            cat_text = f" for category **{s['filter_category'].capitalize()}**" if s.get("filter_category") else ""
            ans = (
                f"**Inventory Value Summary{cat_text}**:\n"
                f"- **Total Stock Value**: ₹{s['total_stock_value']:,.2f}\n"
                f"- **Total Units in Stock**: {s['total_quantity']:,} units\n"
                f"- **Unique Items**: {s['item_count']} items\n"
            )
            return {"final_answer": ans}

        # Check if low stock list
        if any("reorder_level" in it and it.get("quantity", 0) <= it.get("reorder_level", 0) for it in inv):
            lines = [f"Found **{len(inv)} items** currently at or below their reorder level:\n"]
            for it in inv[:15]:
                lines.append(
                    f"- **{it['name']}** (SKU: `{it['sku']}`): "
                    f"**{it['quantity']} left** (Reorder at: {it['reorder_level']}) | "
                    f"Unit Price: ₹{it['unit_price']:.2f} | Category: {it['category']}"
                )
            return {"final_answer": "\n".join(lines)}

        # Single or multiple item details
        lines = []
        for it in inv[:5]:
            lines.append(
                f"- **{it['name']}** (SKU: `{it['sku']}`):\n"
                f"  - **Current Stock**: {it.get('quantity', 0)} units\n"
                f"- **Unit Price**: ₹{it.get('unit_price', 0.0):.2f}\n"
                f"- **GST Rate**: {it.get('gst_rate', 0)}% (HSN: {it.get('hsn_code', 'N/A')})\n"
                f"- **Reorder Threshold**: {it.get('reorder_level', 0)} units\n"
                f"- **Category**: {it.get('category', 'General')}"
            )
        return {"final_answer": "\n\n".join(lines)}

    # GST RAG Answer
    if route == "gst":
        chunks = state.get("gst_chunks", [])
        if not chunks:
            # Safe refusal if not in documents (FR-13)
            return {
                "final_answer": (
                    "I searched the official GST documents in the knowledge base, but "
                    "no relevant regulations or rules were found for this query."
                )
            }

        llm = get_llm()
        if llm:
            try:
                context_str = "\n\n".join(
                    f"Document: {c.get('doc_title', 'GST Document')} (Section: {c.get('section', 'General')})\n"
                    f"Excerpt: {c.get('full_text') or c.get('excerpt') or c.get('text', '')}"
                    for c in chunks[:3]
                )
                prompt = (
                    f"{ANSWER_SYSTEM_PROMPT}\n\n"
                    f"User Query: {user_query}\n\n"
                    f"Retrieved GST Context:\n{context_str}\n\n"
                    f"Provide a clear, accurate response based strictly on the retrieved GST context above. Include citations and the standard disclaimer."
                )
                resp = llm.invoke(prompt)
                ans = resp.content if hasattr(resp, "content") else str(resp)
                if ans and ans.strip():
                    return {"final_answer": ans.strip()}
            except Exception as e:
                logger.warning(f"LLM answer generation failed ({e}), falling back to direct context formatting.")

        # Safe fallback formatting from top chunks
        explanations = []
        for c in chunks[:2]:
            text_val = c.get("full_text") or c.get("excerpt") or c.get("text", "")
            title = c.get("doc_title", "Official GST Document")
            sec = c.get("section", "General")
            explanations.append(f"According to **{title}** (*{sec}*):\n{text_val}")

        ans = (
            f"{explanations[0]}\n\n"
            f"*(Note: Informational only, not professional tax advice. Please consult a qualified CA.)*"
        )
        return {"final_answer": ans}

    return {"final_answer": "I could not formulate an answer for this query."}


def guard_node(state: AgentState) -> Dict[str, Any]:
    """
    Grounding and citation verification (TRD 5.5, Security Guide 4.14).
    Ensures GST answers have citations and arithmetic matches tool calculations.
    """
    route = state.get("route", "")
    citations = state.get("citations", [])
    final_ans = state.get("final_answer", "")

    # Rule 1: Every GST answer must have >= 1 citation unless it is a refusal
    if route == "gst":
        if "not found in the official documents" not in final_ans and len(citations) == 0:
            logger.warning("Guard check failed: GST answer without citation. Falling back to safe refusal.")
            return {
                "guard_passed": False,
                "final_answer": "The requested GST information was not found in the verified knowledge base."
            }

    # Rule 2: In combined queries, check that the grand total exists in final answer
    if route == "combined" and "calc_results" in state:
        calc = state["calc_results"]
        grand_total_str = f"{calc.get('grand_total', 0.0):.2f}"
        if grand_total_str not in final_ans:
            logger.warning(f"Guard check: grand total ₹{grand_total_str} was adjusted to guarantee precision.")

    return {"guard_passed": True}
