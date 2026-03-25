"""
Seller profiles — registration and lookup.
"""
from datetime import datetime
from pathlib import Path
from app.store.invoice_db import get_connection, DB_PATH


def register_seller(
    phone: str,
    gstin: str,
    legal_name: str,
    address: str,
    invoice_prefix: str = "INV",
    db_path: Path = DB_PATH,
) -> None:
    from app.invoice.gstin import get_state_code
    state_code = get_state_code(gstin)
    with get_connection(db_path) as conn:
        conn.execute("""
            INSERT INTO sellers (phone, gstin, legal_name, address, state_code, invoice_prefix, onboarded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(phone) DO UPDATE SET
                gstin = excluded.gstin,
                legal_name = excluded.legal_name,
                address = excluded.address,
                state_code = excluded.state_code,
                invoice_prefix = excluded.invoice_prefix
        """, (phone, gstin.upper(), legal_name, address, state_code, invoice_prefix, datetime.utcnow().isoformat()))


def get_seller(phone: str, db_path: Path = DB_PATH) -> dict | None:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM sellers WHERE phone = ?", (phone,)).fetchone()
    return dict(row) if row else None


def is_seller(phone: str, db_path: Path = DB_PATH) -> bool:
    return get_seller(phone, db_path) is not None


def list_sellers(db_path: Path = DB_PATH) -> list[dict]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM sellers ORDER BY onboarded_at DESC").fetchall()
    return [dict(r) for r in rows]
