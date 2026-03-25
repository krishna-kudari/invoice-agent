"""
WhatsApp webhook message handler.

Routes each inbound message to the correct flow:
  - Seller → seller_handler  (invoice generation from voice notes)
  - Buyer  → buyer_handler   (GSTIN registration + invoice receipt)
"""
from pathlib import Path
from app.models import MessageObject
from app.store.conversation import ConversationStore
from app.store.state_store import SellerStateStore, BuyerStateStore, SellerState
from app.normalizer.text import normalize_text
from app.normalizer.audio import transcribe_audio
from app.normalizer.image import extract_image_text
from app.webhook.router import get_flow
from app.store.invoice_db import DB_PATH


async def handle_message(
    payload: dict,
    store: ConversationStore,
    seller_engine,
    intent_engine,       # kept for backwards compat, unused in new flow
    whatsapp_client,
    seller_state_store: SellerStateStore,
    buyer_state_store: BuyerStateStore,
    db_path: Path = DB_PATH,
) -> None:
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                await _process_single_message(
                    msg, store, seller_engine, whatsapp_client,
                    seller_state_store, buyer_state_store, db_path,
                )


async def _process_single_message(
    msg: dict,
    store: ConversationStore,
    seller_engine,
    whatsapp_client,
    seller_state_store: SellerStateStore,
    buyer_state_store: BuyerStateStore,
    db_path: Path,
) -> None:
    phone = msg["from"]
    msg_type = msg.get("type", "text")

    # ── Normalise to text ────────────────────────────────────────────────────
    if msg_type == "text":
        content = normalize_text(msg["text"]["body"])
    elif msg_type == "audio":
        transcript = await transcribe_audio(msg["audio"]["id"])
        content = transcript   # voice note content, no prefix needed
    elif msg_type == "image":
        extracted = await extract_image_text(msg["image"]["id"])
        content = f"[IMAGE]: {extracted}"
    else:
        return   # unsupported type

    store.append(phone, MessageObject(role="user", type=msg_type, content=content))

    # ── Route ────────────────────────────────────────────────────────────────
    flow = get_flow(phone, db_path)

    if flow == "seller":
        await _handle_seller(phone, content, seller_engine, whatsapp_client,
                             seller_state_store, db_path)
    else:
        await _handle_buyer(phone, content, whatsapp_client,
                            buyer_state_store, db_path)


# ── Seller flow ───────────────────────────────────────────────────────────────

async def _handle_seller(
    seller_phone: str,
    content: str,
    seller_engine,
    whatsapp_client,
    seller_state_store: SellerStateStore,
    db_path: Path,
) -> None:
    from app.store.seller_db import get_seller
    from app.store.buyer_db import (
        get_all_buyers, resolve_buyer,
        add_unregistered_buyer, save_pending_invoice,
    )
    from app.store.catalog_db import (
        get_all_products, lookup_with_hsn_fallback, upsert_product,
    )
    from app.invoice.pipeline import generate_and_send_invoice
    from app.models import InvoiceItem

    seller = get_seller(seller_phone, db_path)
    state_data = seller_state_store.get(seller_phone)
    state = state_data["state"]

    # ── Handle AWAITING_PRICES reply ─────────────────────────────────────────
    if state == SellerState.AWAITING_PRICES:
        pending = state_data["pending"]
        missing_product = pending["missing_price_for"]
        # Parse price from reply: "850" or "850 per kilo" or "850/kg"
        price = _extract_price(content)
        if price is None:
            await whatsapp_client.send_text(seller_phone,
                f"*{missing_product}* ka rate samajh nahi aaya. "
                "Sirf number bhejo, jaise: *850*")
            return
        unit = _extract_unit(content) or pending.get("assumed_unit", "kg")
        upsert_product(seller_phone, missing_product, price, unit, db_path)

        # Re-resolve all items now
        items_raw = pending["items"]
        await _resolve_and_generate(
            seller_phone, pending["buyer_phone"], pending["buyer_gstin"],
            pending["buyer_name"], pending["buyer_state_code"],
            items_raw, seller, whatsapp_client, seller_state_store, db_path,
        )
        return

    # ── Handle AWAITING_BUYER reply ──────────────────────────────────────────
    if state == SellerState.AWAITING_BUYER:
        pending = state_data["pending"]
        buyer_phone = _extract_phone(content)
        if not buyer_phone:
            await whatsapp_client.send_text(seller_phone,
                "Phone number samajh nahi aaya. 10-digit number bhejo.")
            return

        add_unregistered_buyer(buyer_phone, seller_phone, db_path=db_path)
        save_pending_invoice(seller_phone, buyer_phone, pending["items"], db_path)
        seller_state_store.clear(seller_phone)

        await whatsapp_client.send_text(seller_phone,
            f"✅ Invoice ready hai. Buyer ({buyer_phone}) ko GSTIN register karne ka "
            f"message bhej raha hoon.")
        await whatsapp_client.send_text(buyer_phone,
            f"*{seller['legal_name']}* se aapke liye ek invoice ready hai!\n\n"
            f"Apna *GSTIN* bhejo — sirf ek baar. Phir invoices automatic aayenge.\n"
            f"(Agar aapka GSTIN nahi hai to ignore kar sakte hain)"
        )
        from app.store.state_store import BuyerState
        # We set buyer state manually here since buyer_state_store isn't injected
        # It will be resolved when buyer replies with GSTIN via the buyer flow
        return

    # ── Parse fresh voice note ───────────────────────────────────────────────
    known_buyers = [b["nickname"] for b in get_all_buyers(seller_phone, db_path)
                    if b.get("nickname")]
    known_products = [p["product_name"] for p in get_all_products(seller_phone, db_path)]

    result = await seller_engine.process(content, known_buyers, known_products)

    # ── PRICE_UPDATE ─────────────────────────────────────────────────────────
    if result.intent == "PRICE_UPDATE" and result.price_update:
        p = result.price_update
        upsert_product(seller_phone, p.product, p.new_price, p.unit, db_path)
        await whatsapp_client.send_text(seller_phone,
            f"✅ *{p.product.title()}* — ₹{p.new_price:.0f}/{p.unit} updated!")
        return

    # ── INVOICE_REQUEST ───────────────────────────────────────────────────────
    if result.intent == "INVOICE_REQUEST" and result.buyer_identifier:
        buyer = resolve_buyer(
            result.buyer_identifier, result.buyer_identifier_type,
            seller_phone, db_path,
        )

        if not buyer:
            # Unknown buyer — ask for their phone
            seller_state_store.set(seller_phone, SellerState.AWAITING_BUYER, {
                "items": [i.model_dump() for i in result.items],
                "buyer_name_hint": result.buyer_identifier,
            })
            await whatsapp_client.send_text(seller_phone,
                f"*{result.buyer_identifier}* registered nahi hai. "
                "Unka WhatsApp number bhejo:")
            return

        if not buyer.get("gstin"):
            # Buyer exists but hasn't registered GSTIN yet
            save_pending_invoice(
                seller_phone, buyer["phone"],
                [i.model_dump() for i in result.items], db_path,
            )
            await whatsapp_client.send_text(seller_phone,
                f"*{buyer.get('nickname', buyer['phone'])}* ka GSTIN abhi registered "
                "nahi hai. Unhe register karne ka message bhej raha hoon.")
            await whatsapp_client.send_text(buyer["phone"],
                f"*{seller['legal_name']}* se invoice ready hai.\n"
                "Apna GSTIN bhejo (ek baar sirf):")
            return

        await _resolve_and_generate(
            seller_phone, buyer["phone"], buyer["gstin"],
            buyer["legal_name"], buyer["state_code"],
            [i.model_dump() for i in result.items],
            seller, whatsapp_client, seller_state_store, db_path,
        )
        return

    # ── Fallback ──────────────────────────────────────────────────────────────
    await whatsapp_client.send_text(seller_phone,
        "Samajh nahi aaya. Voice note mein bolein:\n"
        "*[Buyer naam] — [item] [quantity], [item] [quantity]*\n"
        "Example: *Suresh — basmati pachaas, tel bees*")


async def _resolve_and_generate(
    seller_phone, buyer_phone, buyer_gstin, buyer_name, buyer_state_code,
    items_raw, seller, whatsapp_client, seller_state_store, db_path,
):
    """Resolve prices from catalog for all items, then generate invoice."""
    from app.store.catalog_db import lookup_with_hsn_fallback
    from app.invoice.pipeline import generate_and_send_invoice
    from app.models import InvoiceItem

    resolved = []
    missing = []

    for item in items_raw:
        name = item["name"] if isinstance(item, dict) else item.name
        qty  = item["qty"]  if isinstance(item, dict) else item.qty
        unit = item["unit"] if isinstance(item, dict) else item.unit
        info = lookup_with_hsn_fallback(seller_phone, name, db_path)
        if info["price"] is None:
            missing.append({"name": name, "qty": qty, "unit": unit,
                            "assumed_unit": info["unit"]})
        else:
            resolved.append(InvoiceItem(name=name, qty=qty, unit=unit,
                                        rate=info["price"]))

    if missing:
        first_missing = missing[0]["name"]
        seller_state_store.set(seller_phone, SellerState.AWAITING_PRICES, {
            "buyer_phone": buyer_phone,
            "buyer_gstin": buyer_gstin,
            "buyer_name": buyer_name,
            "buyer_state_code": buyer_state_code,
            "items": items_raw,
            "missing_price_for": first_missing,
            "assumed_unit": missing[0]["assumed_unit"],
        })
        await whatsapp_client.send_text(seller_phone,
            f"*{first_missing.title()}* ka rate nahi pata. Kya hai? (per kg/L mein)")
        return

    await generate_and_send_invoice(
        seller=seller,
        buyer_phone=buyer_phone,
        buyer_gstin=buyer_gstin,
        buyer_name=buyer_name,
        buyer_state_code=buyer_state_code,
        items=resolved,
        whatsapp_client=whatsapp_client,
        db_path=db_path,
    )
    seller_state_store.clear(seller_phone)


# ── Buyer flow ────────────────────────────────────────────────────────────────

async def _handle_buyer(
    buyer_phone: str,
    content: str,
    whatsapp_client,
    buyer_state_store: BuyerStateStore,
    db_path: Path,
) -> None:
    from app.intent.buyer_engine import handle_buyer_message
    from app.store import seller_db, buyer_db
    from app.invoice.pipeline import generate_and_send_invoice

    async def pipeline_fn(seller, buyer_phone, buyer_gstin, buyer_name,
                          buyer_state_code, items, **kw):
        from app.models import InvoiceItem
        invoice_items = [
            InvoiceItem(name=i["name"], qty=i["qty"], unit=i["unit"], rate=i["rate"])
            for i in items
        ]
        await generate_and_send_invoice(
            seller=seller, buyer_phone=buyer_phone,
            buyer_gstin=buyer_gstin, buyer_name=buyer_name,
            buyer_state_code=buyer_state_code, items=invoice_items,
            whatsapp_client=whatsapp_client, db_path=kw.get("db_path", db_path),
        )

    await handle_buyer_message(
        buyer_phone=buyer_phone,
        message=content,
        buyer_state_store=buyer_state_store,
        seller_db=seller_db,
        buyer_db=buyer_db,
        whatsapp_client=whatsapp_client,
        pipeline=pipeline_fn,
        db_path=db_path,
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_price(text: str) -> float | None:
    import re
    match = re.search(r"\b(\d+(?:\.\d+)?)\b", text)
    return float(match.group(1)) if match else None


def _extract_unit(text: str) -> str | None:
    text_lower = text.lower()
    if any(w in text_lower for w in ["kilo", "kg", "kgs"]):
        return "kg"
    if any(w in text_lower for w in ["liter", "litre", "ltr", "l "]):
        return "L"
    if any(w in text_lower for w in ["piece", "pcs", "unit"]):
        return "pcs"
    return None


def _extract_phone(text: str) -> str | None:
    import re
    match = re.search(r"\b(91)?([6-9]\d{9})\b", text)
    if match:
        return "91" + match.group(2)
    return None
