"""
Tests for SellerEngine — Claude voice note parsing (mocked).
"""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock
from app.intent.seller_engine import SellerEngine, _parse


# ── _parse unit tests (no API) ────────────────────────────────────────────────

def test_parse_invoice_request_by_name():
    data = {
        "intent": "INVOICE_REQUEST",
        "buyer_identifier": "Suresh",
        "buyer_identifier_type": "name",
        "items": [
            {"name": "basmati rice", "qty": 50, "unit": "kg"},
            {"name": "sunflower oil", "qty": 20, "unit": "L"},
        ],
    }
    result = _parse(data)
    assert result.intent == "INVOICE_REQUEST"
    assert result.buyer_identifier == "Suresh"
    assert result.buyer_identifier_type == "name"
    assert len(result.items) == 2
    assert result.items[0].qty == 50
    assert result.items[1].unit == "L"


def test_parse_invoice_request_by_phone():
    data = {
        "intent": "INVOICE_REQUEST",
        "buyer_identifier": "9900001111",
        "buyer_identifier_type": "phone",
        "items": [{"name": "sugar", "qty": 10, "unit": "kg"}],
    }
    result = _parse(data)
    assert result.buyer_identifier_type == "phone"
    assert result.items[0].name == "sugar"


def test_parse_price_update():
    data = {
        "intent": "PRICE_UPDATE",
        "price_update": {"product": "basmati rice", "new_price": 900, "unit": "per kg"},
    }
    result = _parse(data)
    assert result.intent == "PRICE_UPDATE"
    assert result.price_update.product == "basmati rice"
    assert result.price_update.new_price == 900.0


def test_parse_greeting():
    result = _parse({"intent": "GREETING"})
    assert result.intent == "GREETING"
    assert result.items == []


def test_parse_hindi_numbers_converted_by_claude():
    # Claude should convert Hindi numbers before returning JSON
    data = {
        "intent": "INVOICE_REQUEST",
        "buyer_identifier": "Suresh",
        "buyer_identifier_type": "name",
        "items": [{"name": "basmati rice", "qty": 50, "unit": "kg"}],  # pachaas → 50
    }
    result = _parse(data)
    assert result.items[0].qty == 50.0


# ── SellerEngine integration tests (mocked Claude) ───────────────────────────

def _mock_engine(json_response: dict) -> SellerEngine:
    mock_client = AsyncMock()
    mock_msg = MagicMock()
    mock_msg.content = [MagicMock(text=json.dumps(json_response))]
    mock_client.messages.create = AsyncMock(return_value=mock_msg)
    return SellerEngine(anthropic_client=mock_client)


@pytest.mark.asyncio
async def test_engine_invoice_request():
    engine = _mock_engine({
        "intent": "INVOICE_REQUEST",
        "buyer_identifier": "Suresh",
        "buyer_identifier_type": "name",
        "items": [
            {"name": "basmati rice", "qty": 50, "unit": "kg"},
            {"name": "sunflower oil", "qty": 20, "unit": "L"},
        ],
    })
    result = await engine.process("Suresh — basmati pachaas, tel bees",
                                  known_buyers=["Suresh", "Mohan"],
                                  known_products=["basmati rice", "sunflower oil"])
    assert result.intent == "INVOICE_REQUEST"
    assert result.buyer_identifier == "Suresh"
    assert len(result.items) == 2


@pytest.mark.asyncio
async def test_engine_price_update():
    engine = _mock_engine({
        "intent": "PRICE_UPDATE",
        "price_update": {"product": "basmati rice", "new_price": 900, "unit": "per kg"},
    })
    result = await engine.process("basmati aaj 900 ho gaya")
    assert result.intent == "PRICE_UPDATE"
    assert result.price_update.new_price == 900.0


@pytest.mark.asyncio
async def test_engine_new_customer_by_phone():
    engine = _mock_engine({
        "intent": "INVOICE_REQUEST",
        "buyer_identifier": "919900001111",
        "buyer_identifier_type": "phone",
        "items": [{"name": "sugar", "qty": 10, "unit": "kg"}],
    })
    result = await engine.process("naya customer 9900001111 — cheeni das kilo")
    assert result.buyer_identifier_type == "phone"


@pytest.mark.asyncio
async def test_engine_handles_markdown_json():
    mock_client = AsyncMock()
    mock_msg = MagicMock()
    mock_msg.content = [MagicMock(
        text='```json\n{"intent":"GREETING"}\n```'
    )]
    mock_client.messages.create = AsyncMock(return_value=mock_msg)
    engine = SellerEngine(anthropic_client=mock_client)
    result = await engine.process("hello")
    assert result.intent == "GREETING"
