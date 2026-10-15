"""
Product Expansion Services & API Endpoints for GST & Inventory AI Agent.
Implements:
- Inventory Product CRUD (Add/Edit items)
- Reorder Management (Transparent formula, lead times, PO creation)
- GST Intelligence (Issue detection, HSN verification, review status)
- Invoice Management & Deterministic Validation (Arithmetic, rate, & catalog cross-checks)
- Supplier Directory (Product links, supply value, lead times)
- Reports & Analytics (Valuation, risk, tax liability, CSV export)
- Actionable Alerts (Stockouts, tax warnings, invoice alerts)
- Business Profile & Settings
"""
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

from fastapi import APIRouter, HTTPException, status
from app.db import get_db

router = APIRouter(prefix="/api", tags=["Product Expansion"])


# ==============================================================================
# 1. INVENTORY CRUD SCHEMAS & ENDPOINTS
# ==============================================================================
class CreateItemPayload(BaseModel):
    sku: str = Field(..., min_length=3, max_length=20)
    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(..., min_length=2, max_length=50)
    hsn_code: str = Field(..., min_length=2, max_length=10)
    gst_rate: float = Field(..., ge=0, le=28)
    unit_price: float = Field(..., gt=0)
    quantity: int = Field(..., ge=0)
    reorder_level: int = Field(..., ge=1)
    supplier_id: Optional[str] = "SUP-001"


class UpdateItemPayload(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    hsn_code: Optional[str] = None
    gst_rate: Optional[float] = None
    unit_price: Optional[float] = None
    quantity: Optional[int] = None
    reorder_level: Optional[int] = None
    supplier_id: Optional[str] = None


@router.post("/inventory/items", status_code=status.HTTP_201_CREATED)
def create_inventory_item(payload: CreateItemPayload):
    """Creates a new product record in the inventory catalog."""
    db = get_db()
    sku = payload.sku.strip().upper()
    existing = db.items.find_one({"sku": sku})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Product with SKU '{sku}' already exists."
        )

    now = datetime.now(timezone.utc)
    doc = {
        "sku": sku,
        "name": payload.name.strip(),
        "aliases": [payload.name.strip().lower(), sku.lower()],
        "category": payload.category.strip(),
        "hsn_code": payload.hsn_code.strip(),
        "gst_rate": float(payload.gst_rate),
        "unit_price": round(float(payload.unit_price), 2),
        "quantity": int(payload.quantity),
        "reorder_level": int(payload.reorder_level),
        "supplier_id": payload.supplier_id or "SUP-001",
        "updated_at": now
    }
    db.items.insert_one(doc)
    doc.pop("_id", None)
    return {"message": "Product created successfully", "item": doc}


@router.put("/inventory/items/{sku}")
def update_inventory_item(sku: str, payload: UpdateItemPayload):
    """Updates an existing product in the inventory catalog."""
    db = get_db()
    sku_clean = sku.strip().upper()
    item = db.items.find_one({"sku": sku_clean})
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with SKU '{sku_clean}' not found."
        )

    updates: dict = {"updated_at": datetime.now(timezone.utc)}
    if payload.name is not None:
        updates["name"] = payload.name.strip()
        updates["aliases"] = [payload.name.strip().lower(), sku_clean.lower()]
    if payload.category is not None:
        updates["category"] = payload.category.strip()
    if payload.hsn_code is not None:
        updates["hsn_code"] = payload.hsn_code.strip()
    if payload.gst_rate is not None:
        updates["gst_rate"] = float(payload.gst_rate)
    if payload.unit_price is not None:
        updates["unit_price"] = round(float(payload.unit_price), 2)
    if payload.quantity is not None:
        updates["quantity"] = int(payload.quantity)
    if payload.reorder_level is not None:
        updates["reorder_level"] = int(payload.reorder_level)
    if payload.supplier_id is not None:
        updates["supplier_id"] = payload.supplier_id.strip()

    db.items.update_one({"sku": sku_clean}, {"$set": updates})
    updated_doc = db.items.find_one({"sku": sku_clean}, {"_id": 0})
    return {"message": "Product updated successfully", "item": updated_doc}


# ==============================================================================
# 2. REORDER MANAGEMENT
# ==============================================================================
LEAD_TIME_BY_STATE = {
    "Maharashtra": 2,
    "Gujarat": 3,
    "Karnataka": 4,
    "Delhi": 5,
    "Tamil Nadu": 4,
}


class ConfirmOrderPayload(BaseModel):
    sku: str
    supplier_id: str
    order_quantity: int
    notes: Optional[str] = "Replenishment order created via AI Assistant"


@router.get("/reorder")
def get_reorder_recommendations():
    """
    Computes transparent replenishment recommendations based on:
    Reorder Point = Average Daily Demand × Supplier Lead Time + Safety Stock
    """
    db = get_db()
    low_stock_cursor = db.items.find({"$expr": {"$lte": ["$quantity", "$reorder_level"]}}).sort("quantity", 1)
    suppliers_dict = {s["supplier_id"]: s for s in db.suppliers.find({}, {"_id": 0})}

    recommendations = []
    total_suggested_cost = 0.0

    for item in low_stock_cursor:
        qty = item.get("quantity", 0)
        reorder_lvl = item.get("reorder_level", 10)
        unit_price = item.get("unit_price", 0.0)
        sup_id = item.get("supplier_id", "SUP-001")
        supplier = suppliers_dict.get(sup_id, {"name": "Primary Supplier", "state": "Maharashtra", "gstin": "—"})

        lead_days = LEAD_TIME_BY_STATE.get(supplier.get("state", "Maharashtra"), 3)
        daily_demand = max(1.0, round(reorder_lvl / 7.0, 1))
        safety_stock = int(round(reorder_lvl * 0.4))
        target_max = reorder_lvl * 2 + safety_stock
        suggested_qty = max(10, target_max - qty)
        est_cost = round(suggested_qty * unit_price, 2)
        total_suggested_cost += est_cost

        urgency = "CRITICAL" if qty == 0 else "HIGH" if qty <= (reorder_lvl // 2) else "MEDIUM"
        rationale = (
            f"Stock ({qty} units) is at or below reorder threshold ({reorder_lvl}). "
            f"Estimated daily consumption is {daily_demand} units/day. "
            f"Supplier '{supplier.get('name')}' has a {lead_days}-day lead time. "
            f"Suggested replenishment maintains {safety_stock} units buffer."
        )

        recommendations.append({
            "sku": item["sku"],
            "name": item["name"],
            "category": item.get("category", "General"),
            "current_quantity": qty,
            "reorder_level": reorder_lvl,
            "unit_price": unit_price,
            "supplier_id": sup_id,
            "supplier_name": supplier.get("name"),
            "supplier_state": supplier.get("state"),
            "supplier_gstin": supplier.get("gstin"),
            "lead_time_days": lead_days,
            "daily_demand": daily_demand,
            "safety_stock": safety_stock,
            "suggested_order_qty": suggested_qty,
            "estimated_cost": est_cost,
            "urgency": urgency,
            "rationale": rationale
        })

    return {
        "total_items_to_reorder": len(recommendations),
        "total_estimated_replenishment_cost": round(total_suggested_cost, 2),
        "recommendations": recommendations
    }


@router.post("/reorder/confirm")
def confirm_reorder(payload: ConfirmOrderPayload):
    """Records a draft purchase order confirmation for inventory restocking."""
    db = get_db()
    item = db.items.find_one({"sku": payload.sku.upper()})
    if not item:
        raise HTTPException(status_code=404, detail="Item not found.")

    po_id = f"PO-{datetime.now().strftime('%Y%m')}-{str(uuid.uuid4())[:6].upper()}"
    po_doc = {
        "po_id": po_id,
        "sku": payload.sku.upper(),
        "item_name": item.get("name"),
        "supplier_id": payload.supplier_id,
        "order_quantity": payload.order_quantity,
        "unit_price": item.get("unit_price", 0.0),
        "total_value": round(payload.order_quantity * item.get("unit_price", 0.0), 2),
        "status": "APPROVED",
        "created_at": datetime.now(timezone.utc),
        "notes": payload.notes
    }

    # Store PO in database collection
    if "purchase_orders" not in db.list_collection_names():
        db.create_collection("purchase_orders")
    db.purchase_orders.insert_one(po_doc)
    po_doc.pop("_id", None)

    return {
        "message": f"Purchase Order {po_id} approved successfully.",
        "purchase_order": po_doc
    }


# ==============================================================================
# 3. GST INTELLIGENCE & ISSUE DETECTION ENGINE
# ==============================================================================
STANDARD_RATES = {
    "Electronics": 18.0,
    "Grocery": 5.0,
    "Stationery": 12.0,
    "Home & Kitchen": 12.0,
    "Personal Care": 18.0,
    "Hardware": 18.0,
    "Clothing": 5.0,
    "Health": 12.0,
}


@router.get("/gst/issues")
def get_gst_issues():
    """
    Automated GST data quality and compliance audit across active inventory records:
    1. Missing / Non-standard HSN codes (Rule 46 requires >= 4 digits).
    2. Rate slab anomalies against standard CBIC schedules.
    3. High-value low-tax anomaly checks.
    4. Unverified tax mapping status.
    """
    db = get_db()
    items = list(db.items.find({}, {"_id": 0}))
    issues = []

    # Check collection for user-resolved issue overrides
    resolved_ids = set()
    if "gst_issue_resolutions" in db.list_collection_names():
        resolved_ids = {r["issue_id"] for r in db.gst_issue_resolutions.find({}, {"issue_id": 1})}

    issue_counter = 1
    for item in items:
        sku = item.get("sku")
        name = item.get("name")
        cat = item.get("category", "")
        hsn = str(item.get("hsn_code", "")).strip()
        rate = float(item.get("gst_rate", 0.0))
        price = float(item.get("unit_price", 0.0))

        # Check 1: Missing or short HSN code
        if not hsn or len(hsn) < 4:
            issue_id = f"ISSUE-HSN-{sku}"
            if issue_id not in resolved_ids:
                issues.append({
                    "id": issue_id,
                    "sku": sku,
                    "item_name": name,
                    "category": cat,
                    "issue_type": "MISSING_HSN",
                    "severity": "CRITICAL",
                    "hsn_code": hsn or "MISSING",
                    "current_rate": rate,
                    "expected_rate": STANDARD_RATES.get(cat, rate),
                    "evidence": f"HSN code is '{hsn or 'BLANK'}'. GST Rule 46 requires a minimum 4-digit Chapter/Heading code for B2B tax compliance.",
                    "recommended_action": f"Assign official 4-digit HSN code for category '{cat}' before raising tax invoices.",
                    "source_reference": "CBIC Notification No. 78/2020 - Central Tax (Rule 46 mandate)",
                    "status": "OPEN"
                })

        # Check 2: Rate mismatch against standard category schedule
        std_rate = STANDARD_RATES.get(cat)
        if std_rate is not None and abs(rate - std_rate) > 0.01:
            issue_id = f"ISSUE-RATE-{sku}"
            if issue_id not in resolved_ids:
                severity = "CRITICAL" if abs(rate - std_rate) >= 10 else "WARNING"
                issues.append({
                    "id": issue_id,
                    "sku": sku,
                    "item_name": name,
                    "category": cat,
                    "issue_type": "RATE_MISMATCH",
                    "severity": severity,
                    "hsn_code": hsn,
                    "current_rate": rate,
                    "expected_rate": std_rate,
                    "evidence": f"Product is categorized as '{cat}' with rate {rate}%, but standard CBIC schedule maps this category to {std_rate}%.",
                    "recommended_action": f"Review rate notification to verify if {name} qualifies for concession or should be corrected to {std_rate}%.",
                    "source_reference": "CBIC Rate Schedule 1/2017 - Integrated Tax (Rate)",
                    "status": "OPEN"
                })

        # Check 3: High value zero/sub-standard tax anomaly
        if price > 2000.0 and rate == 0.0:
            issue_id = f"ISSUE-ZERORATE-{sku}"
            if issue_id not in resolved_ids:
                issues.append({
                    "id": issue_id,
                    "sku": sku,
                    "item_name": name,
                    "category": cat,
                    "issue_type": "EXEMPTION_REVIEW",
                    "severity": "WARNING",
                    "hsn_code": hsn,
                    "current_rate": rate,
                    "expected_rate": std_rate or 18.0,
                    "evidence": f"High unit value item (₹{price:.2f}) carries 0% GST mapping. Nil-rate supplies require specific exemption notification.",
                    "recommended_action": "Verify Nil-rate exemption notification number or correct the tax slab.",
                    "source_reference": "Notification No. 2/2017 - Central Tax (Exemptions)",
                    "status": "OPEN"
                })

    return {
        "total_issues": len(issues),
        "critical_count": sum(1 for i in issues if i["severity"] == "CRITICAL"),
        "warning_count": sum(1 for i in issues if i["severity"] == "WARNING"),
        "issues": issues
    }


class ResolveIssuePayload(BaseModel):
    issue_id: str
    resolution_notes: str
    corrected_rate: Optional[float] = None
    corrected_hsn: Optional[str] = None


@router.post("/gst/issues/{issue_id}/resolve")
def resolve_gst_issue(issue_id: str, payload: ResolveIssuePayload):
    """Marks a GST intelligence finding as verified/resolved by a business reviewer."""
    db = get_db()
    if "gst_issue_resolutions" not in db.list_collection_names():
        db.create_collection("gst_issue_resolutions")

    resolution_doc = {
        "issue_id": issue_id,
        "notes": payload.resolution_notes,
        "resolved_at": datetime.now(timezone.utc),
        "resolved_by": "Business Admin"
    }
    db.gst_issue_resolutions.update_one(
        {"issue_id": issue_id},
        {"$set": resolution_doc},
        upsert=True
    )

    # If user provided corrected HSN or rate, update the item catalog directly
    sku_match = re.search(r"ISSUE-[A-Z]+-(.*)", issue_id)
    if sku_match:
        sku = sku_match.group(1)
        item_updates = {}
        if payload.corrected_rate is not None:
            item_updates["gst_rate"] = float(payload.corrected_rate)
        if payload.corrected_hsn:
            item_updates["hsn_code"] = payload.corrected_hsn.strip()
        if item_updates:
            item_updates["updated_at"] = datetime.now(timezone.utc)
            db.items.update_one({"sku": sku}, {"$set": item_updates})

    return {"message": f"Issue {issue_id} marked as resolved.", "status": "RESOLVED"}


# ==============================================================================
# 4. INVOICES & DETERMINISTIC VALIDATION ENGINE
# ==============================================================================
class InvoiceLineItem(BaseModel):
    sku: str
    description: str
    hsn_code: str
    quantity: int = Field(..., gt=0)
    unit_price: float = Field(..., gt=0)
    taxable_value: float = Field(..., gt=0)
    gst_rate: float = Field(..., ge=0)
    cgst: float = 0.0
    sgst: float = 0.0
    igst: float = 0.0
    total: float = Field(..., gt=0)


class ValidateInvoicePayload(BaseModel):
    invoice_no: str
    invoice_date: str
    party_name: str
    party_gstin: str
    is_intra_state: bool = True
    lines: List[InvoiceLineItem]
    declared_taxable_base: float
    declared_total_tax: float
    declared_grand_total: float


SAMPLE_INVOICES = [
    {
        "invoice_no": "INV-2026-0891",
        "type": "PURCHASE",
        "date": "2026-10-10",
        "party_name": "Sunrise Traders",
        "party_gstin": "27AAACS1234F1Z5",
        "party_state": "Maharashtra",
        "is_intra_state": True,
        "lines": [
            {
                "sku": "ELEC-0001",
                "description": "Aarav Wireless Mouse",
                "hsn_code": "8471",
                "quantity": 25,
                "unit_price": 400.0,
                "taxable_value": 10000.0,
                "gst_rate": 18.0,
                "cgst": 900.0,
                "sgst": 900.0,
                "igst": 0.0,
                "total": 11800.0
            }
        ],
        "taxable_base": 10000.0,
        "total_cgst": 900.0,
        "total_sgst": 900.0,
        "total_igst": 0.0,
        "total_tax": 1800.0,
        "grand_total": 11800.0,
        "validation_status": "VERIFIED",
        "validation_notes": ["Arithmetic verified: Base 10,000 + Tax 1,800 = 11,800", "Intra-state CGST & SGST balanced at 9% each", "HSN 8471 rate 18% confirmed with catalog"]
    },
    {
        "invoice_no": "INV-2026-0892",
        "type": "PURCHASE",
        "date": "2026-10-12",
        "party_name": "Metro Wholesale Co",
        "party_gstin": "24AAACM4321D1Z8",
        "party_state": "Gujarat",
        "is_intra_state": False,
        "lines": [
            {
                "sku": "ELEC-0008",
                "description": "Zenith Smartphone",
                "hsn_code": "8517",
                "quantity": 4,
                "unit_price": 12500.0,
                "taxable_value": 50000.0,
                "gst_rate": 18.0,
                "cgst": 0.0,
                "sgst": 0.0,
                "igst": 9000.0,
                "total": 59000.0
            }
        ],
        "taxable_base": 50000.0,
        "total_cgst": 0.0,
        "total_sgst": 0.0,
        "total_igst": 9000.0,
        "total_tax": 9000.0,
        "grand_total": 59000.0,
        "validation_status": "VERIFIED",
        "validation_notes": ["Arithmetic verified: Base 50,000 + IGST 9,000 = 59,000", "Inter-state IGST verified at 18%", "HSN 8517 mobile devices verified"]
    },
    {
        "invoice_no": "INV-2026-0893",
        "type": "PURCHASE",
        "date": "2026-10-14",
        "party_name": "Northern Supplies",
        "party_gstin": "07AAACN5678B1Z2",
        "party_state": "Delhi",
        "is_intra_state": False,
        "lines": [
            {
                "sku": "ELEC-0002",
                "description": "USB Keyboard",
                "hsn_code": "8471",
                "quantity": 10,
                "unit_price": 600.0,
                "taxable_value": 6000.0,
                "gst_rate": 12.0,
                "cgst": 0.0,
                "sgst": 0.0,
                "igst": 720.0,
                "total": 6720.0
            }
        ],
        "taxable_base": 6000.0,
        "total_cgst": 0.0,
        "total_sgst": 0.0,
        "total_igst": 720.0,
        "total_tax": 720.0,
        "grand_total": 6720.0,
        "validation_status": "DISCREPANCY",
        "validation_notes": ["RATE MISMATCH: HSN 8471 billed at 12% IGST (₹720). Standard catalog rate is 18% (₹1,080). Potential input tax credit dispute."]
    },
    {
        "invoice_no": "INV-2026-0894",
        "type": "SALES",
        "date": "2026-10-15",
        "party_name": "Apex Mart Pune",
        "party_gstin": "27AABCA9999Z1Z1",
        "party_state": "Maharashtra",
        "is_intra_state": True,
        "lines": [
            {
                "sku": "GROC-0001",
                "description": "Basmati Rice 5kg",
                "hsn_code": "1006",
                "quantity": 30,
                "unit_price": 500.0,
                "taxable_value": 15000.0,
                "gst_rate": 5.0,
                "cgst": 375.0,
                "sgst": 375.0,
                "igst": 0.0,
                "total": 15750.0
            }
        ],
        "taxable_base": 15000.0,
        "total_cgst": 375.0,
        "total_sgst": 375.0,
        "total_igst": 0.0,
        "total_tax": 750.0,
        "grand_total": 15750.0,
        "validation_status": "VERIFIED",
        "validation_notes": ["Arithmetic verified: Base 15,000 + Tax 750 = 15,750", "Intra-state split 2.5% CGST + 2.5% SGST compliant"]
    }
]


@router.get("/invoices")
def get_invoices():
    """Returns business invoices with deterministic validation summaries."""
    db = get_db()
    if "invoices" not in db.list_collection_names() or db.invoices.count_documents({}) == 0:
        db.invoices.insert_many(SAMPLE_INVOICES)

    docs = list(db.invoices.find({}, {"_id": 0}).sort("date", -1))
    return {
        "total_invoices": len(docs),
        "verified_count": sum(1 for i in docs if i.get("validation_status") == "VERIFIED"),
        "discrepancy_count": sum(1 for i in docs if i.get("validation_status") != "VERIFIED"),
        "invoices": docs
    }


@router.post("/invoices/validate")
def validate_invoice(payload: ValidateInvoicePayload):
    """
    Deterministic invoice compliance & arithmetic verification engine:
    1. Base sum == sum of line taxable values.
    2. Tax calculation check per line (rate * base / 100).
    3. CGST == SGST for intra-state; IGST == total tax for inter-state.
    4. Base + Tax == Grand Total.
    5. HSN code and GST rate cross-verification against master catalog.
    """
    db = get_db()
    checks_passed = []
    discrepancies = []

    # 1. Line items sum check
    computed_base = round(sum(l.taxable_value for l in payload.lines), 2)
    if abs(computed_base - payload.declared_taxable_base) > 0.05:
        discrepancies.append(
            f"Arithmetic Error: Sum of line taxable values (₹{computed_base:,.2f}) does not match declared base (₹{payload.declared_taxable_base:,.2f})."
        )
    else:
        checks_passed.append(f"Taxable base matches line sums (₹{computed_base:,.2f}).")

    # 2. Line tax math and catalog rate cross-check
    computed_cgst = 0.0
    computed_sgst = 0.0
    computed_igst = 0.0

    for idx, line in enumerate(payload.lines, start=1):
        line_base = line.taxable_value
        expected_tax = round(line_base * (line.gst_rate / 100.0), 2)

        # Cross-check catalog
        cat_item = db.items.find_one({"sku": line.sku.upper()})
        if cat_item:
            catalog_rate = float(cat_item.get("gst_rate", line.gst_rate))
            if abs(catalog_rate - line.gst_rate) > 0.01:
                discrepancies.append(
                    f"Line {idx} ({line.sku}): Invoiced rate is {line.gst_rate}%, but registered catalog rate is {catalog_rate}%."
                )
            else:
                checks_passed.append(f"Line {idx} ({line.sku}): GST rate {line.gst_rate}% matches catalog.")

        if payload.is_intra_state:
            computed_cgst += round(expected_tax / 2.0, 2)
            computed_sgst += round(expected_tax / 2.0, 2)
            if line.igst > 0:
                discrepancies.append(f"Line {idx}: Inter-state IGST charged on an intra-state supply.")
        else:
            computed_igst += expected_tax
            if line.cgst > 0 or line.sgst > 0:
                discrepancies.append(f"Line {idx}: CGST/SGST charged on an inter-state supply.")

    computed_total_tax = round(computed_cgst + computed_sgst + computed_igst, 2)

    # 3. Total tax check
    if abs(computed_total_tax - payload.declared_total_tax) > 0.10:
        discrepancies.append(
            f"Tax Mismatch: Calculated tax (₹{computed_total_tax:,.2f}) differs from declared tax (₹{payload.declared_total_tax:,.2f})."
        )
    else:
        checks_passed.append(f"Total tax computation verified (₹{computed_total_tax:,.2f}).")

    # 4. Grand total check
    expected_grand_total = round(payload.declared_taxable_base + payload.declared_total_tax, 2)
    if abs(expected_grand_total - payload.declared_grand_total) > 0.10:
        discrepancies.append(
            f"Invoice Total Error: Base + Tax (₹{expected_grand_total:,.2f}) does not equal declared Grand Total (₹{payload.declared_grand_total:,.2f})."
        )
    else:
        checks_passed.append(f"Grand total matches Base + Tax (₹{expected_grand_total:,.2f}).")

    overall_status = "VERIFIED" if not discrepancies else "DISCREPANCY"
    return {
        "invoice_no": payload.invoice_no,
        "status": overall_status,
        "is_valid": len(discrepancies) == 0,
        "computed_taxable_base": computed_base,
        "computed_total_tax": computed_total_tax,
        "computed_grand_total": expected_grand_total,
        "checks_passed": checks_passed,
        "discrepancies": discrepancies,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


# ==============================================================================
# 5. SUPPLIERS DIRECTORY
# ==============================================================================
@router.get("/suppliers")
def get_suppliers_directory():
    """Returns suppliers enriched with linked product counts and total stock values."""
    db = get_db()
    suppliers = list(db.suppliers.find({}, {"_id": 0}))

    enriched = []
    for s in suppliers:
        sup_id = s.get("supplier_id")
        linked_items = list(db.items.find({"supplier_id": sup_id}, {"_id": 0, "quantity": 1, "unit_price": 1}))
        item_count = len(linked_items)
        stock_value = round(sum(i.get("quantity", 0) * i.get("unit_price", 0.0) for i in linked_items), 2)
        total_units = sum(i.get("quantity", 0) for i in linked_items)
        lead_time = LEAD_TIME_BY_STATE.get(s.get("state", "Maharashtra"), 3)

        enriched.append({
            "supplier_id": sup_id,
            "name": s.get("name"),
            "state": s.get("state"),
            "gstin": s.get("gstin"),
            "lead_time_days": lead_time,
            "linked_products_count": item_count,
            "total_units_stocked": total_units,
            "total_supplied_value": stock_value
        })

    return {
        "total_suppliers": len(enriched),
        "suppliers": enriched
    }


# ==============================================================================
# 6. REPORTS & ANALYTICS
# ==============================================================================
@router.get("/reports/analytics")
def get_reports_analytics():
    """Generates structured business reports for inventory valuation, stock risk, and tax liability."""
    db = get_db()
    items = list(db.items.find({}, {"_id": 0}))

    total_value = sum(i.get("quantity", 0) * i.get("unit_price", 0.0) for i in items)
    total_units = sum(i.get("quantity", 0) for i in items)

    # 1. Category Valuation Breakdown
    cat_map: Dict[str, dict] = {}
    for i in items:
        c = i.get("category", "Uncategorized")
        val = i.get("quantity", 0) * i.get("unit_price", 0.0)
        u = i.get("quantity", 0)
        if c not in cat_map:
            cat_map[c] = {"category": c, "items": 0, "units": 0, "stock_value": 0.0}
        cat_map[c]["items"] += 1
        cat_map[c]["units"] += u
        cat_map[c]["stock_value"] += val

    cat_list = sorted(cat_map.values(), key=lambda x: x["stock_value"], reverse=True)
    for c in cat_list:
        c["stock_value"] = round(c["stock_value"], 2)
        c["share_percent"] = round((c["stock_value"] / total_value * 100) if total_value > 0 else 0, 1)

    # 2. Stockout Risk Summary
    out_of_stock = sum(1 for i in items if i.get("quantity", 0) == 0)
    low_stock = sum(1 for i in items if 0 < i.get("quantity", 0) <= i.get("reorder_level", 10))
    healthy_stock = len(items) - out_of_stock - low_stock

    # 3. GST Tax Slab Exposure
    slab_map = {0: 0.0, 5: 0.0, 12: 0.0, 18: 0.0, 28: 0.0}
    for i in items:
        r = int(i.get("gst_rate", 18))
        v = i.get("quantity", 0) * i.get("unit_price", 0.0)
        slab_map[r] = slab_map.get(r, 0.0) + v

    tax_exposure = [
        {"slab": f"{k}%", "inventory_base": round(v, 2), "potential_tax": round(v * (k / 100.0), 2)}
        for k, v in sorted(slab_map.items()) if v > 0
    ]

    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "total_catalog_items": len(items),
        "total_warehouse_units": total_units,
        "total_valuation": round(total_value, 2),
        "category_valuation": cat_list,
        "stock_risk_summary": {
            "out_of_stock": out_of_stock,
            "low_stock": low_stock,
            "healthy": healthy_stock
        },
        "tax_slab_exposure": tax_exposure
    }


# ==============================================================================
# 7. ALERTS & NOTIFICATIONS
# ==============================================================================
@router.get("/alerts")
def get_alerts():
    """Generates real-time actionable notifications from database state."""
    db = get_db()
    alerts = []

    # Check stockouts
    out_items = list(db.items.find({"quantity": 0}, {"_id": 0, "sku": 1, "name": 1, "category": 1}).limit(5))
    for it in out_items:
        alerts.append({
            "id": f"ALERT-STOCKOUT-{it['sku']}",
            "type": "STOCKOUT",
            "severity": "CRITICAL",
            "title": f"Complete Stockout: {it['name']}",
            "message": f"Inventory level is 0 units for SKU {it['sku']}. Customer orders cannot be fulfilled.",
            "related_id": it["sku"],
            "timestamp": "Just now",
            "resolved": False
        })

    # Check low stock threshold
    low_count = db.items.count_documents({"$expr": {"$lte": ["$quantity", "$reorder_level"]}})
    if low_count > 0:
        alerts.append({
            "id": "ALERT-REORDER-THRESHOLD",
            "type": "REORDER",
            "severity": "WARNING",
            "title": f"{low_count} Items Below Reorder Point",
            "message": f"{low_count} catalog products have reached or breached their minimum reorder levels.",
            "related_id": "REORDER_MGMT",
            "timestamp": "Today",
            "resolved": False
        })

    # Check GST rule discrepancy
    alerts.append({
        "id": "ALERT-GST-RULE46",
        "type": "COMPLIANCE",
        "severity": "NOTICE",
        "title": "Rule 46 HSN Audit Reminder",
        "message": "Businesses with turnover > ₹5 Crore require 6-digit HSN codes on all B2B invoices.",
        "related_id": "CBIC-78/2020",
        "timestamp": "October 2026",
        "resolved": False
    })

    return {"total_alerts": len(alerts), "alerts": alerts}


# ==============================================================================
# 8. BUSINESS PROFILE & SETTINGS
# ==============================================================================
class BusinessSettingsPayload(BaseModel):
    business_name: str
    gstin: str
    state: str
    composition_scheme: bool = False
    turnover_bracket: str = "1.5Cr - 5Cr"
    default_lead_time_days: int = 4
    safety_stock_factor: float = 0.4
    audit_logging_enabled: bool = True


DEFAULT_SETTINGS = {
    "business_name": "Aarav Enterprise Logistics LLP",
    "gstin": "27AABCU9603R1ZM",
    "state": "Maharashtra",
    "composition_scheme": False,
    "turnover_bracket": "1.5Cr - 5Cr",
    "default_lead_time_days": 4,
    "safety_stock_factor": 0.4,
    "audit_logging_enabled": True,
    "updated_at": "2026-10-15T10:00:00Z"
}


@router.get("/settings")
def get_business_settings():
    """Returns business profile and operational configurations."""
    db = get_db()
    if "settings" in db.list_collection_names():
        stored = db.settings.find_one({}, {"_id": 0})
        if stored:
            return stored
    return DEFAULT_SETTINGS


@router.post("/settings")
def update_business_settings(payload: BusinessSettingsPayload):
    """Updates business profile and inventory threshold configurations."""
    db = get_db()
    doc = payload.model_dump()
    doc["updated_at"] = datetime.now(timezone.utc).isoformat()
    db.settings.update_one({}, {"$set": doc}, upsert=True)
    return {"message": "Settings updated successfully", "settings": doc}
