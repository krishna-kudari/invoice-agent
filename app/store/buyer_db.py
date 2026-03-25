"""
Buyer profiles — registered per seller.

A buyer is identified by their WhatsApp phone number.
They register their GSTIN once by scanning the seller's QR code.
The seller can also refer to them by nickname (e.g. "Suresh").
"""
from datetime import datetime
from pathlib import Path
from app.store.invoice_db import get_connection, DB_PATH


def register_buyer(
    phone: str,
    seller_phone: str,
    gstin: str,
    legal_name: str,
    state_code: str,
    nickname: str | None = None,
    db_path: Path = DB_PATH,
) -> None:
    with get_connection(db_path) as conn:
        conn.execute("""
            INSERT INTO buyers (phone, seller_phone, gstin, legal_name, state_code, nickname, registered_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(phone, seller_phone) DO UPDATE SET
                gstin = excluded.gstin,
                legal_name = excluded.legal_name,
                state_code = excluded.state_code,
                nickname = COALESCE(excluded.nickname, nickname),
                registered_at = excluded.registered_at
        """, (phone, seller_phone, gstin.upper(), legal_name, state_code,
              nickname, datetime.utcnow().isoformat()))


def add_unregistered_buyer(
    phone: str,
    seller_phone: str,
    nickname: str | None = None,
    db_path: Path = DB_PATH,
) -> None:
    """Add a buyer record before their GSTIN is known (GSTIN will be filled later)."""
    with get_connection(db_path) as conn:
        conn.execute("""
            INSERT OR IGNORE INTO buyers (phone, seller_phone, nickname, registered_at)
            VALUES (?, ?, ?, ?)
        """, (phone, seller_phone, nickname, datetime.utcnow().isoformat()))


def get_buyer_by_phone(
    phone: str,
    seller_phone: str,
    db_path: Path = DB_PATH,
) -> dict | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM buyers WHERE phone = ? AND seller_phone = ?",
            (phone, seller_phone),
        ).fetchone()
    return dict(row) if row else None


def get_buyer_by_nickname(
    nickname: str,
    seller_phone: str,
    db_path: Path = DB_PATH,
) -> dict | None:
    """Case-insensitive nickname lookup — also tries partial match."""
    with get_connection(db_path) as conn:
        # Exact match first
        row = conn.execute(
            "SELECT * FROM buyers WHERE LOWER(nickname) = LOWER(?) AND seller_phone = ?",
            (nickname, seller_phone),
        ).fetchone()
        if row:
            return dict(row)
        # Partial match (nickname contains the search term)
        row = conn.execute(
            "SELECT * FROM buyers WHERE LOWER(nickname) LIKE LOWER(?) AND seller_phone = ?",
            (f"%{nickname}%", seller_phone),
        ).fetchone()
    return dict(row) if row else None


def resolve_buyer(
    identifier: str,
    identifier_type: str,
    seller_phone: str,
    db_path: Path = DB_PATH,
) -> dict | None:
    """
    Resolve a buyer from either a phone number or nickname.
    Returns the buyer dict, or None if not found / GSTIN not yet registered.
    """
    if identifier_type == "phone":
        return get_buyer_by_phone(identifier, seller_phone, db_path)
    return get_buyer_by_nickname(identifier, seller_phone, db_path)


def get_all_buyers(seller_phone: str, db_path: Path = DB_PATH) -> list[dict]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM buyers WHERE seller_phone = ? ORDER BY registered_at DESC",
            (seller_phone,),
        ).fetchall()
    return [dict(r) for r in rows]


def is_gstin_registered(phone: str, seller_phone: str, db_path: Path = DB_PATH) -> bool:
    buyer = get_buyer_by_phone(phone, seller_phone, db_path)
    return bool(buyer and buyer.get("gstin"))


def save_pending_invoice(
    seller_phone: str,
    buyer_phone: str,
    items: list[dict],
    db_path: Path = DB_PATH,
) -> int:
    """Store a pending invoice to complete once buyer registers GSTIN."""
    import json
    with get_connection(db_path) as conn:
        cur = conn.execute("""
            INSERT INTO pending_invoices (seller_phone, buyer_phone, items_json, created_at)
            VALUES (?, ?, ?, ?)
        """, (seller_phone, buyer_phone, json.dumps(items), datetime.utcnow().isoformat()))
        return cur.lastrowid


def pop_pending_invoice(
    seller_phone: str,
    buyer_phone: str,
    db_path: Path = DB_PATH,
) -> dict | None:
    """Return and delete the most recent pending invoice for this buyer."""
    import json
    with get_connection(db_path) as conn:
        row = conn.execute("""
            SELECT * FROM pending_invoices
            WHERE seller_phone = ? AND buyer_phone = ?
            ORDER BY created_at DESC LIMIT 1
        """, (seller_phone, buyer_phone)).fetchone()
        if row:
            conn.execute("DELETE FROM pending_invoices WHERE id = ?", (row["id"],))
            result = dict(row)
            result["items"] = json.loads(result["items_json"])
            return result
    return None
