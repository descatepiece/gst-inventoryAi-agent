import pytest
from app.db import get_db
from scripts.seed_inventory import seed_database
from app.tools.inventory import (
    find_item,
    get_item,
    list_low_stock,
    stock_value_summary
)


@pytest.fixture(autouse=True)
def setup_db():
    """Ensure database has seeded demo records."""
    seed_database()


def test_find_item_exact_sku():
    res = find_item("ELEC-001")
    assert len(res["items"]) >= 1
    assert res["items"][0]["sku"] in ("ELEC-001", "ELEC-0001")
    assert "Mouse" in res["items"][0]["name"]


def test_find_item_fuzzy_typo():
    """Verify RapidFuzz handles typos like 'wireles mous'."""
    res = find_item("wireles mous")
    assert len(res["items"]) >= 1
    assert res["items"][0]["sku"] in ("ELEC-001", "ELEC-0001")


def test_list_low_stock():
    """Verify items below or equal to reorder level are identified."""
    low = list_low_stock(limit=50)
    assert len(low) > 0
    for item in low:
        assert item["quantity"] <= item["reorder_level"]


def test_stock_value_summary():
    """Verify aggregate calculation of inventory value."""
    summary = stock_value_summary()
    assert summary["item_count"] > 0
    assert summary["total_quantity"] > 0
    assert summary["total_stock_value"] > 0
    assert "Electronics" in summary["category_breakdown"]
