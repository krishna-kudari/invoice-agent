"""
FastAPI application — entry point.

Routes:
  GET  /webhook              — WhatsApp webhook verification
  POST /webhook              — Inbound WhatsApp messages
  POST /onboard/seller       — Register a new seller (called from web form or admin)
  GET  /onboard/qr/{phone}   — Returns the WhatsApp deep-link for buyer QR code
  GET  /health               — Health check
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Response, HTTPException
from pydantic import BaseModel
import redis.asyncio as aioredis

from app.config import settings
from app.store.conversation import ConversationStore
from app.store.state_store import SellerStateStore, BuyerStateStore
from app.store.invoice_db import init_db
from app.store.seller_db import register_seller, get_seller
from app.webhook.verifier import verify_webhook
from app.webhook.handler import handle_message
from app.intent.seller_engine import SellerEngine
from app.intent.engine import IntentEngine  # kept for legacy
from app.whatsapp.client import WhatsAppClient

# ── Singletons ────────────────────────────────────────────────────────────────
_redis = None
_store = None
_seller_state_store = None
_buyer_state_store = None
_seller_engine = None
_intent_engine = None
_wa_client = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _redis, _store, _seller_state_store, _buyer_state_store
    global _seller_engine, _intent_engine, _wa_client
    _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    _store = ConversationStore(_redis)
    _seller_state_store = SellerStateStore(_redis)
    _buyer_state_store = BuyerStateStore(_redis)
    _seller_engine = SellerEngine()
    _intent_engine = IntentEngine()
    _wa_client = WhatsAppClient()
    init_db()
    yield
    await _redis.aclose()


app = FastAPI(title="Invoice Agent", lifespan=lifespan)


# ── WhatsApp webhook ──────────────────────────────────────────────────────────

@app.get("/webhook")
async def webhook_verify(request: Request):
    challenge = await verify_webhook(request)
    return Response(content=challenge, media_type="text/plain")


@app.post("/webhook")
async def webhook_receive(request: Request):
    payload = await request.json()
    await handle_message(
        payload=payload,
        store=_store,
        seller_engine=_seller_engine,
        intent_engine=_intent_engine,
        whatsapp_client=_wa_client,
        seller_state_store=_seller_state_store,
        buyer_state_store=_buyer_state_store,
    )
    return {"status": "ok"}


# ── Seller onboarding ─────────────────────────────────────────────────────────

class SellerOnboardRequest(BaseModel):
    phone: str           # e.g. "919876543210"
    gstin: str           # 15-char GSTIN
    legal_name: str
    address: str
    invoice_prefix: str = "INV"


@app.post("/onboard/seller")
async def onboard_seller(body: SellerOnboardRequest):
    """
    Register a seller. Called from admin panel or onboarding form.
    In production, this should be authenticated.
    """
    from app.invoice.gstin import validate_gstin
    gstin_info = await validate_gstin(body.gstin)
    if not gstin_info["valid"]:
        raise HTTPException(400, f"Invalid GSTIN: {gstin_info.get('error')}")

    # Use GST API legal name if available, else use provided
    legal_name = gstin_info.get("legal_name") or body.legal_name
    register_seller(
        phone=body.phone,
        gstin=body.gstin,
        legal_name=legal_name,
        address=body.address,
        invoice_prefix=body.invoice_prefix,
    )
    return {
        "status": "registered",
        "seller": get_seller(body.phone),
        "qr_link": _wa_deeplink(body.phone),
    }


@app.get("/onboard/qr/{seller_phone}")
async def get_qr_link(seller_phone: str):
    """
    Returns the WhatsApp deep-link the seller should print as a QR code.
    When a buyer scans this, it opens WhatsApp pre-filled with "start {seller_phone}".
    """
    seller = get_seller(seller_phone)
    if not seller:
        raise HTTPException(404, "Seller not found")
    return {
        "seller": seller["legal_name"],
        "wa_link": _wa_deeplink(seller_phone),
        "instructions": (
            "Print this link as a QR code and stick it at your counter. "
            "When buyers scan it, they get registered automatically."
        ),
    }


@app.get("/health")
async def health():
    return {"status": "ok", "service": "invoice-agent"}


def _wa_deeplink(seller_phone: str) -> str:
    """WhatsApp deep-link: opens chat with bot, pre-filled with registration message."""
    bot_number = settings.whatsapp_phone_number_id  # use bot's number
    import urllib.parse
    text = urllib.parse.quote(f"start {seller_phone}")
    return f"https://wa.me/{bot_number}?text={text}"
