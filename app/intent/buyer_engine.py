"""
BuyerEngine — handles the buyer's GSTIN registration conversation.

This is a simple state machine (not Claude-driven) because the flow is:
  1. Buyer scans QR → sends "start {seller_phone}"
  2. Bot asks for GSTIN
  3. Buyer sends GSTIN
  4. Bot validates → saves → confirms

If there's a pending invoice for this buyer, it's completed automatically.
"""
import re
from app.invoice.gstin import validate_gstin

# GSTIN regex — 15 chars, starts with 2-digit state code
GSTIN_RE = re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z]{1}[A-Z\d]{1}Z[A-Z\d]{1}\b")


def extract_gstin(text: str) -> str | None:
    """Try to pull a valid-looking GSTIN from a free-text message."""
    text_upper = text.upper().strip()
    match = GSTIN_RE.search(text_upper)
    if match:
        return match.group(0)
    # Also try the whole message stripped if it looks like a GSTIN
    cleaned = re.sub(r"[\s:\-]", "", text_upper)
    if len(cleaned) == 15 and GSTIN_RE.match(cleaned):
        return cleaned
    return None


def extract_seller_phone_from_start(text: str) -> str | None:
    """Parse 'start 919876543210' → '919876543210'"""
    text = text.strip().lower()
    if text.startswith("start"):
        parts = text.split()
        if len(parts) >= 2:
            phone = parts[1].strip()
            if phone.isdigit() and len(phone) >= 10:
                return phone
    return None


async def handle_buyer_message(
    buyer_phone: str,
    message: str,
    buyer_state_store,
    seller_db,
    buyer_db,
    whatsapp_client,
    pipeline,
    db_path=None,
) -> None:
    """
    Route buyer message based on current state.
    """
    kwargs = {"db_path": db_path} if db_path else {}
    state_data = buyer_state_store.get(buyer_phone)
    state = state_data.get("state", "IDLE")

    # ── New buyer scanning QR ─────────────────────────────────────────────────
    seller_phone = extract_seller_phone_from_start(message)
    if seller_phone:
        seller = seller_db.get_seller(seller_phone, **kwargs)
        if not seller:
            await whatsapp_client.send_text(buyer_phone,
                "Yeh seller registered nahi hai. Sahi QR scan karo.")
            return
        buyer_state_store.set_awaiting_gstin(buyer_phone, seller_phone)
        await whatsapp_client.send_text(
            buyer_phone,
            f"*{seller['legal_name']}* ke liye invoice service mein aapka swagat hai! 🙏\n\n"
            f"Apna *GSTIN* ek baar bhejo — hamesha ke liye save ho jayega.\n"
            f"(GST Invoice ke liye jaruri hai)"
        )
        return

    # ── Buyer providing GSTIN ─────────────────────────────────────────────────
    if state == "AWAITING_GSTIN":
        seller_phone = state_data.get("seller_phone")
        gstin = extract_gstin(message)
        if not gstin:
            await whatsapp_client.send_text(buyer_phone,
                "GSTIN sahi format mein nahi laga. 15-character ka hota hai, jaise:\n"
                "29ABCDE1234F1Z5\n\nDobara bhejo.")
            return

        # Validate with GST API
        gstin_info = await validate_gstin(gstin)
        if not gstin_info["valid"]:
            await whatsapp_client.send_text(buyer_phone,
                f"GSTIN *{gstin}* valid nahi mila: {gstin_info.get('error')}\n"
                "Check karke dobara bhejo.")
            return

        legal_name = gstin_info.get("legal_name", "Unknown")
        state_code = gstin_info.get("state_code", gstin[:2])

        buyer_db.register_buyer(
            phone=buyer_phone,
            seller_phone=seller_phone,
            gstin=gstin,
            legal_name=legal_name,
            state_code=state_code,
            **kwargs,
        )
        buyer_state_store.clear(buyer_phone)

        await whatsapp_client.send_text(
            buyer_phone,
            f"✅ *{legal_name}* — GSTIN saved!\n\n"
            f"Ab jab bhi invoice chahiye, woh automatically aapke paas aayega. "
            f"Kuch karne ki zarurat nahi. 🎉"
        )

        # Complete any pending invoice
        if pipeline:
            pending = buyer_db.pop_pending_invoice(seller_phone, buyer_phone, **kwargs)
            if pending:
                seller = seller_db.get_seller(seller_phone, **kwargs)
                await pipeline(
                    seller=seller,
                    buyer_phone=buyer_phone,
                    buyer_gstin=gstin,
                    buyer_name=legal_name,
                    buyer_state_code=state_code,
                    items=pending["items"],
                    **kwargs,
                )
        return

    # ── Unknown state — buyer messaged without scanning QR ───────────────────
    await whatsapp_client.send_text(
        buyer_phone,
        "Namaste! 🙏\n\n"
        "GST invoice ke liye apne seller ka QR code scan karo.\n"
        "Ek baar GSTIN register karo — phir invoices automatically milte rahenge."
    )
