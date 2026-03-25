"""
Tests for buyer_engine — GSTIN registration state machine.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock
import fakeredis
from app.store.invoice_db import init_db
from app.store.seller_db import register_seller
from app.store.buyer_db import register_buyer, get_buyer_by_phone
from app.store.state_store import BuyerStateStore, BuyerState
from app.intent.buyer_engine import extract_gstin, extract_seller_phone_from_start, handle_buyer_message
from app.store import seller_db, buyer_db

SELLER_PHONE = "919876543210"
BUYER_PHONE  = "919900001111"


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "test.db"
    init_db(p)
    register_seller(SELLER_PHONE, "29ABCDE1234F1Z5", "Ramesh Kirana", "MG Road, BLR", "RK", p)
    return p


@pytest.fixture
def buyer_state_store():
    r = fakeredis.FakeRedis(decode_responses=True)
    return BuyerStateStore(r)


# ── extract_gstin ─────────────────────────────────────────────────────────────

def test_extract_gstin_plain():
    assert extract_gstin("29ABCDE1234F1Z5") == "29ABCDE1234F1Z5"


def test_extract_gstin_with_spaces():
    assert extract_gstin("my gstin: 29ABCDE1234F1Z5 thanks") == "29ABCDE1234F1Z5"


def test_extract_gstin_lowercase_converted():
    result = extract_gstin("29abcde1234f1z5")
    assert result == "29ABCDE1234F1Z5"


def test_extract_gstin_invalid_returns_none():
    assert extract_gstin("hello world") is None
    assert extract_gstin("12345") is None


# ── extract_seller_phone_from_start ──────────────────────────────────────────

def test_extract_start_message():
    assert extract_seller_phone_from_start("start 919876543210") == "919876543210"


def test_extract_start_message_case_insensitive():
    assert extract_seller_phone_from_start("START 919876543210") == "919876543210"


def test_extract_start_invalid():
    assert extract_seller_phone_from_start("hello there") is None


# ── handle_buyer_message — QR scan ──────────────────────────────────────────

@pytest.mark.asyncio
async def test_buyer_scans_qr(db, buyer_state_store):
    wa = AsyncMock()
    # seller_db.get_seller receives db_path via **kwargs from handle_buyer_message
    await handle_buyer_message(
        buyer_phone=BUYER_PHONE,
        message=f"start {SELLER_PHONE}",
        buyer_state_store=buyer_state_store,
        seller_db=seller_db,
        buyer_db=buyer_db,
        whatsapp_client=wa,
        pipeline=None,
        db_path=db,
    )
    state = buyer_state_store.get(BUYER_PHONE)
    assert state["state"] == BuyerState.AWAITING_GSTIN
    assert state["seller_phone"] == SELLER_PHONE
    wa.send_text.assert_called_once()
    msg = wa.send_text.call_args[0][1]
    assert "GSTIN" in msg


@pytest.mark.asyncio
async def test_buyer_unknown_seller_qr(db, buyer_state_store):
    wa = AsyncMock()
    # Send a start message for a seller that doesn't exist in the test DB
    await handle_buyer_message(
        buyer_phone=BUYER_PHONE,
        message="start 919000000000",
        buyer_state_store=buyer_state_store,
        seller_db=seller_db,
        buyer_db=buyer_db,
        whatsapp_client=wa,
        pipeline=None,
        db_path=db,
    )
    msg = wa.send_text.call_args[0][1]
    assert "registered nahi" in msg


@pytest.mark.asyncio
async def test_buyer_provides_invalid_gstin(db, buyer_state_store):
    buyer_state_store.set_awaiting_gstin(BUYER_PHONE, SELLER_PHONE)
    wa = AsyncMock()

    await handle_buyer_message(
        buyer_phone=BUYER_PHONE,
        message="my gstin is BADGSTIN",
        buyer_state_store=buyer_state_store,
        seller_db=seller_db,
        buyer_db=buyer_db,
        whatsapp_client=wa,
        pipeline=None,
        db_path=db,
    )
    msg = wa.send_text.call_args[0][1]
    assert "sahi format" in msg


@pytest.mark.asyncio
async def test_buyer_random_message_no_state(db, buyer_state_store):
    wa = AsyncMock()
    await handle_buyer_message(
        buyer_phone=BUYER_PHONE,
        message="hello what is this",
        buyer_state_store=buyer_state_store,
        seller_db=seller_db,
        buyer_db=buyer_db,
        whatsapp_client=wa,
        pipeline=None,
        db_path=db,
    )
    msg = wa.send_text.call_args[0][1]
    assert "QR" in msg or "scan" in msg.lower()
