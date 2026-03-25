"""
Tests for seller_db — registration and lookup.
"""
import pytest
from app.store.invoice_db import init_db
from app.store.seller_db import register_seller, get_seller, is_seller, list_sellers


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "test.db"
    init_db(p)
    return p


def test_register_and_get(db):
    register_seller("919876543210", "29ABCDE1234F1Z5",
                    "Ramesh Kirana", "MG Road, Bengaluru", "RK", db)
    s = get_seller("919876543210", db)
    assert s["gstin"] == "29ABCDE1234F1Z5"
    assert s["legal_name"] == "Ramesh Kirana"
    assert s["invoice_prefix"] == "RK"
    assert s["state_code"] == "29"


def test_is_seller_true(db):
    register_seller("919876543210", "29ABCDE1234F1Z5", "Ramesh", "Addr", "RK", db)
    assert is_seller("919876543210", db) is True


def test_is_seller_false(db):
    assert is_seller("911111111111", db) is False


def test_upsert_on_re_register(db):
    register_seller("919876543210", "29ABCDE1234F1Z5", "Old Name", "Addr", "RK", db)
    register_seller("919876543210", "29ABCDE1234F1Z5", "New Name", "New Addr", "NW", db)
    s = get_seller("919876543210", db)
    assert s["legal_name"] == "New Name"
    assert s["invoice_prefix"] == "NW"


def test_list_sellers(db):
    register_seller("911111111111", "29ABCDE1234F1Z5", "Seller A", "Addr", "SA", db)
    register_seller("912222222222", "27XYZAB1234X1Z5", "Seller B", "Addr", "SB", db)
    sellers = list_sellers(db)
    assert len(sellers) == 2
