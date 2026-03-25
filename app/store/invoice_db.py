"""
Invoice record store — SQLite for dev, swap DSN for Postgres in prod.
Uses raw sqlite3 to keep dependencies minimal.
"""
import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path("invoices.db")


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    with get_connection(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS invoices (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_no      TEXT UNIQUE NOT NULL,
                seller_phone    TEXT,
                seller_gstin    TEXT NOT NULL,
                buyer_gstin     TEXT NOT NULL,
                buyer_name      TEXT,
                buyer_state     TEXT,
                invoice_date    TEXT NOT NULL,
                items_json      TEXT NOT NULL,
                taxable_value   REAL NOT NULL,
                cgst            REAL NOT NULL DEFAULT 0,
                sgst            REAL NOT NULL DEFAULT 0,
                igst            REAL NOT NULL DEFAULT 0,
                total           REAL NOT NULL,
                pdf_path        TEXT,
                created_at      TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS invoice_sequence (
                prefix      TEXT PRIMARY KEY,
                fiscal_year TEXT NOT NULL,
                counter     INTEGER NOT NULL DEFAULT 0
            )
        """)
        # ── Seller profiles ───────────────────────────────────────────────
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sellers (
                phone           TEXT PRIMARY KEY,
                gstin           TEXT NOT NULL,
                legal_name      TEXT NOT NULL,
                address         TEXT NOT NULL,
                state_code      TEXT NOT NULL,
                invoice_prefix  TEXT NOT NULL DEFAULT 'INV',
                onboarded_at    TEXT NOT NULL
            )
        """)
        # ── Registered buyers (per seller) ────────────────────────────────
        conn.execute("""
            CREATE TABLE IF NOT EXISTS buyers (
                phone           TEXT NOT NULL,
                seller_phone    TEXT NOT NULL,
                gstin           TEXT,
                legal_name      TEXT,
                state_code      TEXT,
                nickname        TEXT,
                registered_at   TEXT,
                PRIMARY KEY (phone, seller_phone)
            )
        """)
        # ── Product catalog (per seller) ──────────────────────────────────
        conn.execute("""
            CREATE TABLE IF NOT EXISTS catalog (
                seller_phone    TEXT NOT NULL,
                product_name    TEXT NOT NULL,
                hsn_code        TEXT,
                gst_rate        REAL,
                unit            TEXT,
                price           REAL NOT NULL,
                updated_at      TEXT NOT NULL,
                PRIMARY KEY (seller_phone, product_name)
            )
        """)
        # ── Pending invoices waiting for buyer GSTIN ──────────────────────
        conn.execute("""
            CREATE TABLE IF NOT EXISTS pending_invoices (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                seller_phone    TEXT NOT NULL,
                buyer_phone     TEXT NOT NULL,
                items_json      TEXT NOT NULL,
                created_at      TEXT NOT NULL
            )
        """)


def next_invoice_number(prefix: str, db_path: Path = DB_PATH) -> str:
    fiscal_year = _current_fiscal_year()
    with get_connection(db_path) as conn:
        conn.execute("""
            INSERT INTO invoice_sequence (prefix, fiscal_year, counter)
            VALUES (?, ?, 1)
            ON CONFLICT(prefix) DO UPDATE SET
                counter = CASE
                    WHEN fiscal_year != excluded.fiscal_year
                    THEN 1
                    ELSE counter + 1
                END,
                fiscal_year = excluded.fiscal_year
        """, (prefix, fiscal_year))
        row = conn.execute(
            "SELECT counter FROM invoice_sequence WHERE prefix = ?", (prefix,)
        ).fetchone()
    return f"{prefix}/{fiscal_year}/{row['counter']:04d}"


def save_invoice(record: dict, db_path: Path = DB_PATH) -> None:
    with get_connection(db_path) as conn:
        conn.execute("""
            INSERT INTO invoices
              (invoice_no, seller_gstin, buyer_gstin, buyer_name, buyer_state,
               invoice_date, items_json, taxable_value, cgst, sgst, igst,
               total, pdf_path, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            record["invoice_no"],
            record["seller_gstin"],
            record["buyer_gstin"],
            record.get("buyer_name"),
            record.get("buyer_state"),
            record["invoice_date"],
            json.dumps(record["items"]),
            record["taxable_value"],
            record.get("cgst", 0),
            record.get("sgst", 0),
            record.get("igst", 0),
            record["total"],
            record.get("pdf_path"),
            datetime.utcnow().isoformat(),
        ))


def get_monthly_invoices(year: int, month: int, db_path: Path = DB_PATH) -> list[dict]:
    prefix = f"{year}-{month:02d}"
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM invoices WHERE invoice_date LIKE ?", (f"{prefix}%",)
        ).fetchall()
    return [dict(r) for r in rows]


def _current_fiscal_year() -> str:
    now = datetime.utcnow()
    # Indian fiscal year: April–March
    if now.month >= 4:
        return f"{now.year}-{str(now.year + 1)[2:]}"
    return f"{now.year - 1}-{str(now.year)[2:]}"
