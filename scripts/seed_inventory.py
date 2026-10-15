"""
Seed script: fills MongoDB with ~150 FAKE inventory items for the
GST & Inventory AI Assistant demo.

IMPORTANT
- All data is synthetic (fake suppliers, fake GSTINs).
- GST rates and HSN codes below are SAMPLE values for the demo.
  Before going live, check each rate against the official GST rate
  notification you ingest into your RAG index, and fix any mismatch,
  so the database and the documents agree.

Setup:
    pip install pymongo python-dotenv
    # .env file (same folder):
    # MONGODB_URI=mongodb+srv://<user>:<password>@<cluster>.mongodb.net/
    # DB_NAME=gst_inventory

Run:
    python seed_inventory.py
"""
import os
import random
from datetime import datetime, timezone

from dotenv import load_dotenv
from pymongo import ASCENDING, MongoClient, TEXT

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")
DB_NAME = os.getenv("DB_NAME", "gst_inventory")

random.seed(42)  # same data every run, so evaluation answers stay stable

# (base product, category, hsn_code (sample), gst_rate (sample), min_price, max_price)
CATALOG = [
    # Electronics
    ("Wireless Mouse", "Electronics", "8471", 18, 350, 1500),
    ("USB Keyboard", "Electronics", "8471", 18, 500, 2500),
    ("Bluetooth Headphones", "Electronics", "8518", 18, 800, 6000),
    ("Power Bank", "Electronics", "8507", 18, 700, 3000),
    ("USB-C Charger", "Electronics", "8504", 18, 400, 2000),
    ("LED Bulb 9W", "Electronics", "8539", 18, 80, 250),
    ("Extension Board", "Electronics", "8536", 18, 250, 900),
    ("Smartphone", "Electronics", "8517", 18, 8000, 45000),
    # Grocery / packaged food
    ("Basmati Rice 5kg", "Grocery", "1006", 5, 450, 900),
    ("Wheat Flour 5kg", "Grocery", "1101", 5, 200, 320),
    ("Refined Sunflower Oil 1L", "Grocery", "1512", 5, 120, 190),
    ("Tea Powder 500g", "Grocery", "0902", 5, 180, 380),
    ("Sugar 1kg", "Grocery", "1701", 5, 40, 60),
    ("Biscuits Family Pack", "Grocery", "1905", 5, 30, 120),
    ("Instant Noodles Pack", "Grocery", "1902", 12, 10, 60),
    ("Packaged Fruit Juice 1L", "Grocery", "2009", 12, 70, 140),
    # Stationery
    ("Notebook A4 200 pages", "Stationery", "4820", 12, 40, 120),
    ("Ball Pen Box (10)", "Stationery", "9608", 18, 50, 180),
    ("Printer Paper A4 Ream", "Stationery", "4802", 12, 220, 450),
    ("Stapler", "Stationery", "8472", 18, 80, 300),
    ("Marker Set", "Stationery", "9608", 18, 60, 250),
    # Home & kitchen
    ("Steel Water Bottle 1L", "Home & Kitchen", "7323", 12, 200, 900),
    ("Non-stick Frying Pan", "Home & Kitchen", "7615", 12, 400, 1800),
    ("Plastic Storage Container Set", "Home & Kitchen", "3924", 18, 150, 700),
    ("Bedsheet Double", "Home & Kitchen", "6302", 5, 350, 1500),
    ("Electric Kettle 1.5L", "Home & Kitchen", "8516", 18, 700, 2200),
    # Personal care
    ("Bathing Soap Pack of 4", "Personal Care", "3401", 18, 80, 220),
    ("Shampoo 340ml", "Personal Care", "3305", 18, 150, 480),
    ("Toothpaste 150g", "Personal Care", "3306", 18, 60, 140),
    ("Hand Sanitizer 500ml", "Personal Care", "3808", 18, 100, 320),
    # Hardware
    ("Screwdriver Set", "Hardware", "8205", 18, 150, 700),
    ("PVC Pipe 1 inch", "Hardware", "3917", 18, 90, 350),
    ("Paint Bucket 4L", "Hardware", "3209", 18, 600, 2200),
    ("Door Lock Set", "Hardware", "8301", 18, 250, 1500),
    # Clothing
    ("Cotton T-Shirt", "Clothing", "6109", 5, 200, 700),
    ("Denim Jeans", "Clothing", "6203", 5, 700, 2500),
    ("School Bag", "Clothing", "4202", 18, 400, 1800),
    # Medical / health (non-prescription)
    ("Adhesive Bandage Box", "Health", "3005", 12, 40, 150),
    ("Digital Thermometer", "Health", "9025", 18, 150, 500),
]

VARIANTS = ["Standard", "Premium", "Economy", "Pro", "Mini"]
BRANDS = ["Aarav", "Zenith", "Kaveri", "Nova", "Sahyadri", "Prime", "Orbit", "Veda"]

SUPPLIERS = [
    {"supplier_id": "SUP-001", "name": "Sunrise Traders", "state": "Maharashtra"},
    {"supplier_id": "SUP-002", "name": "Metro Wholesale Co", "state": "Gujarat"},
    {"supplier_id": "SUP-003", "name": "Deccan Distributors", "state": "Karnataka"},
    {"supplier_id": "SUP-004", "name": "Northern Supplies", "state": "Delhi"},
    {"supplier_id": "SUP-005", "name": "Coastal Imports", "state": "Tamil Nadu"},
]
# Obviously fake GSTINs (demo only)
for i, s in enumerate(SUPPLIERS, start=1):
    s["gstin"] = f"00FAKE{i:04d}A1Z{i}"

CATEGORY_PREFIX = {
    "Electronics": "ELEC",
    "Grocery": "GROC",
    "Stationery": "STAT",
    "Home & Kitchen": "HOME",
    "Personal Care": "PERS",
    "Hardware": "HARD",
    "Clothing": "CLTH",
    "Health": "HLTH",
}


def build_items(target=150):
    items, counters = [], {}
    now = datetime.now(timezone.utc)
    rows = []
    for base in CATALOG:
        rows.append(base)
    # cycle through the catalog with variants until we reach the target
    while len(rows) < target:
        rows.append(random.choice(CATALOG))

    used_names = set()
    for name, category, hsn, gst, pmin, pmax in rows:
        brand = random.choice(BRANDS)
        variant = random.choice(VARIANTS)
        full_name = f"{brand} {name}" if len(used_names) < len(CATALOG) else f"{brand} {name} {variant}"
        if full_name in used_names:
            full_name = f"{full_name} {random.randint(2, 9)}"
        used_names.add(full_name)

        prefix = CATEGORY_PREFIX[category]
        counters[prefix] = counters.get(prefix, 0) + 1
        sku = f"{prefix}-{counters[prefix]:04d}"

        reorder_level = random.choice([5, 10, 15, 20, 30])
        # about 20% of items are deliberately LOW on stock (good for demo questions)
        if random.random() < 0.20:
            quantity = random.randint(0, reorder_level)
        else:
            quantity = random.randint(reorder_level + 1, reorder_level * 8)

        items.append({
            "sku": sku,
            "name": full_name,
            "aliases": [name.lower(), full_name.lower()],
            "category": category,
            "hsn_code": hsn,
            "gst_rate": gst,
            "unit_price": float(round(random.uniform(pmin, pmax), 2)),
            "quantity": quantity,
            "reorder_level": reorder_level,
            "supplier_id": random.choice(SUPPLIERS)["supplier_id"],
            "updated_at": now,
        })
    return items


def seed_database(target_db=None):
    if target_db is not None:
        db = target_db
    elif MONGODB_URI:
        client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=8000)
        client.admin.command("ping")
        db = client[DB_NAME]
    else:
        from app.db import get_db
        db = get_db()

    # Fresh start every run
    db.items.drop()
    db.suppliers.drop()

    items = build_items(150)
    db.items.insert_many(items)
    db.suppliers.insert_many(SUPPLIERS)

    # Indexes
    try:
        db.items.create_index([("sku", ASCENDING)], unique=True)
        db.items.create_index([("category", ASCENDING)])
        db.items.create_index([("quantity", ASCENDING)])
        db.items.create_index([("name", TEXT), ("aliases", TEXT)])
    except Exception:
        pass

    low = db.items.count_documents({"$expr": {"$lte": ["$quantity", "$reorder_level"]}})
    print(f"Inserted {db.items.count_documents({})} items and "
          f"{db.suppliers.count_documents({})} suppliers into '{getattr(db, 'name', DB_NAME)}'.")
    print(f"Items at or below reorder level: {low}")


def main():
    if not MONGODB_URI:
        raise SystemExit("MONGODB_URI missing. Add it to your .env file.")
    seed_database()


if __name__ == "__main__":
    main()