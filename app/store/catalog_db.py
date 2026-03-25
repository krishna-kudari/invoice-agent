"""
Product catalog — per seller, built passively from voice notes.

Seller says "basmati 850/kg" once → saved forever.
Next time: "basmati pachaas" → price already known.
Price change: "basmati aaj 900 ho gaya" → updated in place.
"""
from datetime import datetime
from pathlib import Path
from app.store.invoice_db import get_connection, DB_PATH
from app.invoice.hsn import lookup as hsn_lookup


def upsert_product(
    seller_phone: str,
    product_name: str,
    price: float,
    unit: str,
    db_path: Path = DB_PATH,
) -> None:
    """Add or update a product. HSN + GST rate auto-derived from product name."""
    name_norm = product_name.lower().strip()
    hsn_info = hsn_lookup(name_norm)
    with get_connection(db_path) as conn:
        conn.execute("""
            INSERT INTO catalog (seller_phone, product_name, hsn_code, gst_rate, unit, price, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(seller_phone, product_name) DO UPDATE SET
                price = excluded.price,
                unit = excluded.unit,
                updated_at = excluded.updated_at
        """, (seller_phone, name_norm, hsn_info["hsn"], hsn_info["gst_rate"],
              unit, price, datetime.utcnow().isoformat()))


def get_product(
    seller_phone: str,
    product_name: str,
    db_path: Path = DB_PATH,
) -> dict | None:
    """Exact match, then substring match on stored product names."""
    name_norm = product_name.lower().strip()
    with get_connection(db_path) as conn:
        # Exact match
        row = conn.execute(
            "SELECT * FROM catalog WHERE seller_phone = ? AND product_name = ?",
            (seller_phone, name_norm),
        ).fetchone()
        if row:
            return dict(row)
        # Substring: query term found inside stored name
        row = conn.execute(
            "SELECT * FROM catalog WHERE seller_phone = ? AND product_name LIKE ?",
            (seller_phone, f"%{name_norm}%"),
        ).fetchone()
        if row:
            return dict(row)
        # Reverse substring: stored name found inside query term
        rows = conn.execute(
            "SELECT * FROM catalog WHERE seller_phone = ?",
            (seller_phone,),
        ).fetchall()
    for r in rows:
        if r["product_name"] in name_norm:
            return dict(r)
    return None


def lookup_with_hsn_fallback(
    seller_phone: str,
    product_name: str,
    db_path: Path = DB_PATH,
) -> dict:
    """
    Returns product info with price (from catalog) and HSN/rate (from catalog or hsn.py).
    Price will be None if not in catalog yet.
    """
    catalog_entry = get_product(seller_phone, product_name, db_path)
    hsn_info = hsn_lookup(product_name)
    if catalog_entry:
        return {
            "product_name": product_name,
            "price": catalog_entry["price"],
            "unit": catalog_entry.get("unit", "pcs"),
            "hsn_code": catalog_entry.get("hsn_code") or hsn_info["hsn"],
            "gst_rate": catalog_entry.get("gst_rate") if catalog_entry.get("gst_rate") is not None else hsn_info["gst_rate"],
            "in_catalog": True,
        }
    return {
        "product_name": product_name,
        "price": None,  # unknown — seller must provide
        "unit": "kg",
        "hsn_code": hsn_info["hsn"],
        "gst_rate": hsn_info["gst_rate"],
        "in_catalog": False,
    }


def get_all_products(seller_phone: str, db_path: Path = DB_PATH) -> list[dict]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM catalog WHERE seller_phone = ? ORDER BY product_name",
            (seller_phone,),
        ).fetchall()
    return [dict(r) for r in rows]
