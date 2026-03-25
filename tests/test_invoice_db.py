"""
Tests for invoice DB — sequential numbering and record storage.
"""
import pytest
from pathlib import Path
import tempfile
from app.store.invoice_db import init_db, next_invoice_number, save_invoice, get_monthly_invoices


@pytest.fixture
def tmp_db(tmp_path):
    db = tmp_path / "test_invoices.db"
    init_db(db)
    return db


def test_sequential_invoice_numbers(tmp_db):
    n1 = next_invoice_number("RK", tmp_db)
    n2 = next_invoice_number("RK", tmp_db)
    n3 = next_invoice_number("RK", tmp_db)
    assert n1.endswith("/0001")
    assert n2.endswith("/0002")
    assert n3.endswith("/0003")


def test_different_prefixes_independent(tmp_db):
    n1 = next_invoice_number("RK", tmp_db)
    n2 = next_invoice_number("XY", tmp_db)
    assert n1.endswith("/0001")
    assert n2.endswith("/0001")


def test_save_and_retrieve_invoice(tmp_db):
    invoice_no = next_invoice_number("RK", tmp_db)
    save_invoice({
        "invoice_no": invoice_no,
        "seller_gstin": "29SELLER1234S1Z5",
        "buyer_gstin": "29BUYER1234B1Z5",
        "buyer_name": "Test Buyer",
        "buyer_state": "29",
        "invoice_date": "2026-03-24",
        "items": [{"name": "rice", "qty": 10, "unit": "kg", "rate": 50}],
        "taxable_value": 500.0,
        "cgst": 12.5,
        "sgst": 12.5,
        "igst": 0.0,
        "total": 525.0,
        "pdf_path": "/tmp/test.pdf",
    }, tmp_db)

    records = get_monthly_invoices(2026, 3, tmp_db)
    assert len(records) == 1
    assert records[0]["invoice_no"] == invoice_no
    assert records[0]["total"] == 525.0
