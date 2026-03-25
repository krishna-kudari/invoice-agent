"""
SellerEngine — Claude parses the seller's voice notes into structured intent.

The seller's message can be:
  1. INVOICE_REQUEST  — "Suresh — basmati pachaas, tel bees"
  2. PRICE_UPDATE     — "basmati aaj 900 ho gaya"
  3. GREETING/UNCLEAR — anything else

Claude receives:
  - The seller's message (already transcribed if audio)
  - Known buyer names for this seller (for name resolution)
  - Known catalog products (for context)

Returns a SellerIntentResult.
"""
import json
from anthropic import AsyncAnthropic
from pydantic import BaseModel
from typing import Literal
from app.config import settings

SYSTEM_PROMPT = """You are parsing messages from an Indian kirana (grocery) store seller
who is using a WhatsApp bot to generate GST invoices.

The seller speaks in Hindi, Hinglish (Hindi+English mix), or English.
Messages are transcribed from voice notes — expect natural speech, Hindi numbers, abbreviations.

Hindi number words to know:
  ek=1, do=2, teen=3, char=4, paanch=5, chhe=6, saat=7, aath=8, nau=9, das=10,
  gyarah=11, barah=12, pandarah=15, bees=20, pachees=25, tees=30, chaalis=40,
  pachaas=50, saath=60, sattar=70, assi=80, nabbe=90, sau=100,
  dhai sau=250, paanch sau=500, hazaar=1000

Common product names in Hindi/Hinglish:
  tel/tela = oil, chawal/chaawal = rice, cheeni/chini = sugar,
  atta/aatta = wheat flour, dal = lentils, namak = salt

Respond ONLY with valid JSON matching this schema:

{
  "intent": "INVOICE_REQUEST" | "PRICE_UPDATE" | "GREETING" | "UNCLEAR",

  // For INVOICE_REQUEST:
  "buyer_identifier": "<name or phone number of buyer>",
  "buyer_identifier_type": "name" | "phone",
  "items": [
    { "name": "<product name in English>", "qty": <number>, "unit": "<kg|L|pcs|g|ml>" }
  ],

  // For PRICE_UPDATE:
  "price_update": {
    "product": "<product name in English>",
    "new_price": <number>,
    "unit": "<per kg|per L|per pcs>"
  },

  // Always:
  "reply": null
}

Rules:
- Translate Hindi product names to English in item names (tel → oil, cheeni → sugar, etc.)
- buyer_identifier can be a name ("Suresh") or phone number ("9900001111")
- If seller says "naya customer" + phone number → buyer_identifier_type = "phone"
- qty must be a number (convert Hindi words: pachaas → 50, bees → 20)
- unit: infer from product if not stated (rice/sugar/atta → kg, oil → L)
- For PRICE_UPDATE, extract new price number only (not full invoice)
- Set reply to null always — the handler decides what to say
- Do NOT output anything except the JSON"""


class SellerItemRaw(BaseModel):
    name: str
    qty: float
    unit: str


class PriceUpdate(BaseModel):
    product: str
    new_price: float
    unit: str


class SellerIntentResult(BaseModel):
    intent: Literal["INVOICE_REQUEST", "PRICE_UPDATE", "GREETING", "UNCLEAR"]
    buyer_identifier: str | None = None
    buyer_identifier_type: Literal["name", "phone"] | None = None
    items: list[SellerItemRaw] = []
    price_update: PriceUpdate | None = None
    reply: str | None = None


class SellerEngine:
    def __init__(self, anthropic_client: AsyncAnthropic | None = None):
        self._client = anthropic_client or AsyncAnthropic(api_key=settings.anthropic_api_key)

    async def process(
        self,
        message: str,
        known_buyers: list[str] | None = None,    # buyer nicknames for context
        known_products: list[str] | None = None,  # catalog product names
    ) -> SellerIntentResult:
        context_lines = []
        if known_buyers:
            context_lines.append(f"Known buyers for this seller: {', '.join(known_buyers)}")
        if known_products:
            context_lines.append(f"Products in catalog: {', '.join(known_products)}")

        user_content = message
        if context_lines:
            user_content = "\n".join(context_lines) + "\n\nMessage: " + message

        response = await self._client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=512,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
        )

        raw = response.content[0].text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        data = json.loads(raw)
        return _parse(data)


def _parse(data: dict) -> SellerIntentResult:
    intent = data.get("intent", "UNCLEAR")
    items = [
        SellerItemRaw(name=i["name"], qty=float(i.get("qty", 1)), unit=i.get("unit", "pcs"))
        for i in data.get("items") or []
    ]
    price_update = None
    if data.get("price_update"):
        p = data["price_update"]
        price_update = PriceUpdate(
            product=p["product"],
            new_price=float(p["new_price"]),
            unit=p.get("unit", "per kg"),
        )
    return SellerIntentResult(
        intent=intent,
        buyer_identifier=data.get("buyer_identifier"),
        buyer_identifier_type=data.get("buyer_identifier_type"),
        items=items,
        price_update=price_update,
    )
