"""
Tests for catalog_db — product price storage and lookup with fuzzy matching.
"""
import pytest
from app.store.invoice_db import init_db
from app.store.catalog_db import upsert_product, get_product, lookup_with_hsn_fallback, get_all_products

SELLER = "919876543210"


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "test.db"
    init_db(p)
    return p


def test_upsert_and_get(db):
    upsert_product(SELLER, "basmati rice", 850.0, "kg", db)
    p = get_product(SELLER, "basmati rice", db)
    assert p["price"] == 850.0
    assert p["unit"] == "kg"
    assert p["hsn_code"] == "1006"
    assert p["gst_rate"] == 5


def test_price_update(db):
    upsert_product(SELLER, "basmati rice", 850.0, "kg", db)
    upsert_product(SELLER, "basmati rice", 900.0, "kg", db)
    p = get_product(SELLER, "basmati rice", db)
    assert p["price"] == 900.0


def test_case_insensitive_lookup(db):
    upsert_product(SELLER, "basmati rice", 850.0, "kg", db)
    assert get_product(SELLER, "Basmati Rice", db) is not None
    assert get_product(SELLER, "BASMATI RICE", db) is not None


def test_substring_lookup(db):
    upsert_product(SELLER, "basmati rice", 850.0, "kg", db)
    # "basmati" should match "basmati rice"
    p = get_product(SELLER, "basmati", db)
    assert p is not None
    assert p["price"] == 850.0


def test_catalog_isolated_per_seller(db):
    upsert_product(SELLER, "sugar", 50.0, "kg", db)
    other_seller = "911111111111"
    assert get_product(other_seller, "sugar", db) is None


def test_lookup_with_hsn_fallback_in_catalog(db):
    upsert_product(SELLER, "sunflower oil", 120.0, "L", db)
    info = lookup_with_hsn_fallback(SELLER, "sunflower oil", db)
    assert info["price"] == 120.0
    assert info["in_catalog"] is True
    assert info["hsn_code"] == "1512"


def test_lookup_with_hsn_fallback_not_in_catalog(db):
    info = lookup_with_hsn_fallback(SELLER, "basmati rice", db)
    assert info["price"] is None
    assert info["in_catalog"] is False
    assert info["hsn_code"] == "1006"   # still gets HSN from hsn.py


def test_get_all_products(db):
    upsert_product(SELLER, "sugar", 50.0, "kg", db)
    upsert_product(SELLER, "salt", 20.0, "kg", db)
    products = get_all_products(SELLER, db)
    assert len(products) == 2
