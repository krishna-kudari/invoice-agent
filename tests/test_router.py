"""
Tests for webhook router — seller vs buyer routing.
"""
import pytest
from app.store.invoice_db import init_db
from app.store.seller_db import register_seller
from app.webhook.router import get_flow


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "test.db"
    init_db(p)
    return p


def test_registered_seller_routes_to_seller(db):
    register_seller("919876543210", "29ABCDE1234F1Z5", "Ramesh Kirana", "Addr", "RK", db)
    assert get_flow("919876543210", db) == "seller"


def test_unknown_number_routes_to_buyer(db):
    assert get_flow("919900001111", db) == "buyer"


def test_buyer_routes_to_buyer_even_if_registered_elsewhere(db):
    # Buyers are never in the sellers table — always routed to buyer
    assert get_flow("911111111111", db) == "buyer"
