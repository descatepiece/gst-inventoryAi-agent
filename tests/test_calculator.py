import pytest
from app.tools.calculator import calculate_gst, calculate_sale_tax


def test_intra_state_gst_calculation():
    """Verify 18% GST splits equally into 9% CGST and 9% SGST."""
    result = calculate_gst(base_amount=1000.0, gst_rate=18.0, intra_state=True)
    assert result["base_amount"] == 1000.0
    assert result["gst_rate"] == 18.0
    assert result["cgst_rate"] == 9.0
    assert result["sgst_rate"] == 9.0
    assert result["igst_rate"] == 0.0
    assert result["cgst_amount"] == 90.0
    assert result["sgst_amount"] == 90.0
    assert result["igst_amount"] == 0.0
    assert result["total_tax"] == 180.0
    assert result["grand_total"] == 1180.0


def test_inter_state_gst_calculation():
    """Verify inter-state supply charges 100% IGST."""
    result = calculate_gst(base_amount=2500.0, gst_rate=12.0, intra_state=False)
    assert result["base_amount"] == 2500.0
    assert result["cgst_amount"] == 0.0
    assert result["sgst_amount"] == 0.0
    assert result["igst_amount"] == 300.0
    assert result["total_tax"] == 300.0
    assert result["grand_total"] == 2800.0


def test_sale_tax_with_quantity():
    """Verify multiplication of quantity * unit_price and tax calculation."""
    # 5 units @ ₹599 each = ₹2,995 base
    result = calculate_sale_tax(quantity=5, unit_price=599.0, gst_rate=18.0, intra_state=True)
    assert result["quantity"] == 5.0
    assert result["unit_price"] == 599.0
    assert result["base_amount"] == 2995.0
    assert result["cgst_amount"] == 269.55
    assert result["sgst_amount"] == 269.55
    assert result["total_tax"] == 539.10
    assert result["grand_total"] == 3534.10


def test_zero_rate_gst():
    """Verify 0% GST (e.g. food grains, salt)."""
    result = calculate_gst(base_amount=500.0, gst_rate=0.0, intra_state=True)
    assert result["total_tax"] == 0.0
    assert result["grand_total"] == 500.0
