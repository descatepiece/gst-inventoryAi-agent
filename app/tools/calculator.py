from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Any, Union


def round_currency(val: Decimal) -> Decimal:
    """Rounds currency amounts to 2 decimal places using standard ROUND_HALF_UP."""
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_gst(
    base_amount: Union[float, int, str, Decimal],
    gst_rate: Union[float, int, str, Decimal],
    intra_state: bool = True
) -> Dict[str, Any]:
    """
    Deterministic GST calculation (TRD 5.6 / FR-17).
    Guarantees 0 hallucinated arithmetic.

    - Intra-state (within same state): CGST = gst_rate / 2, SGST = gst_rate / 2
    - Inter-state (between different states): IGST = gst_rate

    Returns:
        Dict with base_amount, rate, cgst_rate, sgst_rate, igst_rate,
        cgst_amount, sgst_amount, igst_amount, total_tax, grand_total.
    """
    base = Decimal(str(base_amount))
    rate = Decimal(str(gst_rate))

    if intra_state:
        cgst_rate = rate / Decimal("2")
        sgst_rate = rate / Decimal("2")
        igst_rate = Decimal("0")

        cgst_amount = round_currency(base * (cgst_rate / Decimal("100")))
        sgst_amount = round_currency(base * (sgst_rate / Decimal("100")))
        igst_amount = Decimal("0.00")
        total_tax = round_currency(cgst_amount + sgst_amount)
    else:
        cgst_rate = Decimal("0")
        sgst_rate = Decimal("0")
        igst_rate = rate

        cgst_amount = Decimal("0.00")
        sgst_amount = Decimal("0.00")
        igst_amount = round_currency(base * (igst_rate / Decimal("100")))
        total_tax = igst_amount

    grand_total = round_currency(base + total_tax)

    return {
        "base_amount": float(base),
        "gst_rate": float(rate),
        "intra_state": intra_state,
        "cgst_rate": float(cgst_rate),
        "sgst_rate": float(sgst_rate),
        "igst_rate": float(igst_rate),
        "cgst_amount": float(cgst_amount),
        "sgst_amount": float(sgst_amount),
        "igst_amount": float(igst_amount),
        "total_tax": float(total_tax),
        "grand_total": float(grand_total),
        "summary": (
            f"Base: ₹{base:.2f}, GST ({rate}%): ₹{total_tax:.2f} "
            f"({'CGST: ₹' + str(cgst_amount) + ' + SGST: ₹' + str(sgst_amount) if intra_state else 'IGST: ₹' + str(igst_amount)}), "
            f"Total: ₹{grand_total:.2f}"
        )
    }


def calculate_sale_tax(
    quantity: Union[int, float],
    unit_price: Union[float, int, str, Decimal],
    gst_rate: Union[float, int, str, Decimal],
    intra_state: bool = True
) -> Dict[str, Any]:
    """
    Computes total sale value and tax on a given quantity of items.
    """
    qty = Decimal(str(quantity))
    price = Decimal(str(unit_price))
    base = round_currency(qty * price)

    res = calculate_gst(base, gst_rate, intra_state=intra_state)
    res["quantity"] = float(qty)
    res["unit_price"] = float(price)
    return res
