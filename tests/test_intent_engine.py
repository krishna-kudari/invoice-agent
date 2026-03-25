"""
Tests for IntentEngine — mocks Claude to test parsing and state logic.
"""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.models import MessageObject
from app.intent.engine import IntentEngine, _parse_result


# ── _parse_result unit tests (no API call) ───────────────────────────────────

def test_parse_incomplete_invoice_request():
    data = {
        "intent": "INVOICE_REQUEST",
        "is_complete": False,
        "extracted": {"buyer_gstin": None, "items": []},
        "reply": "Buyer ka GSTIN batao"
    }
    result = _parse_result(data)
    assert result.intent == "INVOICE_REQUEST"
    assert result.is_complete is False
    assert result.reply == "Buyer ka GSTIN batao"


def test_parse_complete_invoice_request():
    data = {
        "intent": "INVOICE_REQUEST",
        "is_complete": True,
        "extracted": {
            "buyer_gstin": "29ABCDE1234F1Z5",
            "items": [
                {"name": "basmati rice", "qty": 50, "unit": "kg", "rate": 850},
                {"name": "sunflower oil", "qty": 20, "unit": "L", "rate": 120},
            ]
        },
        "reply": None
    }
    result = _parse_result(data)
    assert result.is_complete is True
    assert result.extracted.buyer_gstin == "29ABCDE1234F1Z5"
    assert len(result.extracted.items) == 2
    assert result.extracted.items[0].name == "basmati rice"
    assert result.extracted.items[0].qty == 50
    assert result.reply is None


def test_parse_greeting():
    result = _parse_result({"intent": "GREETING", "is_complete": False, "extracted": None, "reply": "Namaste!"})
    assert result.intent == "GREETING"
    assert result.extracted is None


def test_parse_out_of_scope():
    result = _parse_result({"intent": "OUT_OF_SCOPE", "is_complete": False, "extracted": None, "reply": "Yeh mujhe nahi pata"})
    assert result.intent == "OUT_OF_SCOPE"


# ── IntentEngine integration tests (mocked Claude API) ──────────────────────

def _make_mock_client(json_response: dict):
    mock_client = AsyncMock()
    mock_msg = MagicMock()
    mock_msg.content = [MagicMock(text=json.dumps(json_response))]
    mock_client.messages.create = AsyncMock(return_value=mock_msg)
    return mock_client


@pytest.mark.asyncio
async def test_engine_greeting():
    mock_client = _make_mock_client({
        "intent": "GREETING",
        "is_complete": False,
        "extracted": None,
        "reply": "Namaste! Invoice chahiye to batao."
    })
    engine = IntentEngine(anthropic_client=mock_client)
    history = [MessageObject(role="user", type="text", content="Hello")]
    result = await engine.process(history)
    assert result.intent == "GREETING"
    assert result.reply is not None


@pytest.mark.asyncio
async def test_engine_invoice_missing_gstin():
    mock_client = _make_mock_client({
        "intent": "INVOICE_REQUEST",
        "is_complete": False,
        "extracted": {"buyer_gstin": None, "items": []},
        "reply": "Buyer ka GSTIN batao bhai"
    })
    engine = IntentEngine(anthropic_client=mock_client)
    history = [MessageObject(role="user", type="text", content="invoice chahiye")]
    result = await engine.process(history)
    assert result.intent == "INVOICE_REQUEST"
    assert result.is_complete is False
    assert "GSTIN" in result.reply


@pytest.mark.asyncio
async def test_engine_complete_after_multi_turn():
    mock_client = _make_mock_client({
        "intent": "INVOICE_REQUEST",
        "is_complete": True,
        "extracted": {
            "buyer_gstin": "29ABCDE1234F1Z5",
            "items": [{"name": "basmati rice", "qty": 50, "unit": "kg", "rate": 850}]
        },
        "reply": None
    })
    engine = IntentEngine(anthropic_client=mock_client)
    history = [
        MessageObject(role="user", type="text", content="invoice chahiye"),
        MessageObject(role="assistant", type="text", content="GSTIN batao"),
        MessageObject(role="user", type="text", content="29ABCDE1234F1Z5"),
        MessageObject(role="assistant", type="text", content="Kya bheja?"),
        MessageObject(role="user", type="audio", content="[VOICE]: 50kg basmati rice 850 per kg"),
        MessageObject(role="user", type="text", content="bas ho gaya"),
    ]
    result = await engine.process(history)
    assert result.is_complete is True
    assert result.extracted.buyer_gstin == "29ABCDE1234F1Z5"
    assert result.reply is None


@pytest.mark.asyncio
async def test_engine_handles_markdown_wrapped_json():
    """Claude sometimes wraps response in ```json ... ``` — must parse correctly."""
    mock_client = AsyncMock()
    mock_msg = MagicMock()
    mock_msg.content = [MagicMock(text='```json\n{"intent":"GREETING","is_complete":false,"extracted":null,"reply":"Hi!"}\n```')]
    mock_client.messages.create = AsyncMock(return_value=mock_msg)

    engine = IntentEngine(anthropic_client=mock_client)
    result = await engine.process([MessageObject(role="user", type="text", content="hi")])
    assert result.intent == "GREETING"
