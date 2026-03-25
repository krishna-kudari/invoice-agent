"""
Tests for buyer_db — registration, nickname lookup, pending invoices.
"""
import pytest
from app.store.invoice_db import init_db
from app.store.buyer_db import (
    register_buyer, get_buyer_by_phone, get_buyer_by_nickname,
    resolve_buyer, is_gstin_registered, get_all_buyers,
    add_unregistered_buyer, save_pending_invoice, pop_pending_invoice,
)

SELLER = "919876543210"
BUYER  = "919900001111"


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "test.db"
    init_db(p)
    return p


def test_register_and_get_by_phone(db):
    register_buyer(BUYER, SELLER, "29ABCDE1234F1Z5", "Suresh Enterprises", "29", "Suresh", db)
    b = get_buyer_by_phone(BUYER, SELLER, db)
    assert b["gstin"] == "29ABCDE1234F1Z5"
    assert b["nickname"] == "Suresh"


def test_get_buyer_by_nickname_exact(db):
    register_buyer(BUYER, SELLER, "29ABCDE1234F1Z5", "Suresh Enterprises", "29", "Suresh", db)
    b = get_buyer_by_nickname("Suresh", SELLER, db)
    assert b is not None
    assert b["phone"] == BUYER


def test_get_buyer_by_nickname_case_insensitive(db):
    register_buyer(BUYER, SELLER, "29ABCDE1234F1Z5", "Suresh Ent", "29", "Suresh", db)
    assert get_buyer_by_nickname("suresh", SELLER, db) is not None
    assert get_buyer_by_nickname("SURESH", SELLER, db) is not None


def test_resolve_by_name(db):
    register_buyer(BUYER, SELLER, "29ABCDE1234F1Z5", "Suresh Ent", "29", "Suresh", db)
    b = resolve_buyer("Suresh", "name", SELLER, db)
    assert b["phone"] == BUYER


def test_resolve_by_phone(db):
    register_buyer(BUYER, SELLER, "29ABCDE1234F1Z5", "Suresh Ent", "29", None, db)
    b = resolve_buyer(BUYER, "phone", SELLER, db)
    assert b["gstin"] == "29ABCDE1234F1Z5"


def test_is_gstin_registered_true(db):
    register_buyer(BUYER, SELLER, "29ABCDE1234F1Z5", "Suresh Ent", "29", "Suresh", db)
    assert is_gstin_registered(BUYER, SELLER, db) is True


def test_is_gstin_registered_false(db):
    add_unregistered_buyer(BUYER, SELLER, "Suresh", db)
    assert is_gstin_registered(BUYER, SELLER, db) is False


def test_buyers_isolated_per_seller(db):
    register_buyer(BUYER, SELLER, "29ABCDE1234F1Z5", "Suresh Ent", "29", "Suresh", db)
    other_seller = "911111111111"
    assert get_buyer_by_phone(BUYER, other_seller, db) is None


def test_pending_invoice_save_and_pop(db):
    items = [{"name": "rice", "qty": 50, "unit": "kg", "rate": 850}]
    save_pending_invoice(SELLER, BUYER, items, db)
    pending = pop_pending_invoice(SELLER, BUYER, db)
    assert pending is not None
    assert pending["items"][0]["name"] == "rice"
    # Should be deleted after pop
    assert pop_pending_invoice(SELLER, BUYER, db) is None
