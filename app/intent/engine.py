"""
IntentEngine — uses Claude to classify intent and extract structured data
from the conversation history.

Returns an IntentResult:
  - intent: INVOICE_REQUEST | GREETING | UNCLEAR | OUT_OF_SCOPE
  - is_complete: True when buyer GSTIN + at least one item are known
  - extracted: structured ExtractedInvoiceData
  - reply: next question to ask the user (None when complete)
"""
import json
from anthropic import AsyncAnthropic
from app.config import settings
from app.models import IntentResult, ExtractedInvoiceData, InvoiceItem, MessageObject

SYSTEM_PROMPT = """You are an AI assistant for a WhatsApp-based GST invoice generation service in India.
Sellers (kirana store owners) and their buyers communicate in Hindi, Hinglish, or English.

Analyse the conversation history and respond ONLY with a valid JSON object matching this schema:

{
  "intent": "INVOICE_REQUEST" | "GREETING" | "UNCLEAR" | "OUT_OF_SCOPE",
  "is_complete": true | false,
  "extracted": {
    "buyer_gstin": "<15-char GSTIN or null>",
    "items": [
      { "name": "<item name>", "qty": <number>, "unit": "<kg|L|pcs|...>", "rate": <number> }
    ]
  } | null,
  "reply": "<Hindi/English message to ask for missing info, or null if complete>"
}

Rules:
- intent is INVOICE_REQUEST if the user is asking for a GST invoice or providing invoice details.
- is_complete = true ONLY when you have buyer_gstin AND at least one item with qty and rate.
- If buyer_gstin is missing, reply asking for it (e.g. "Buyer ka GSTIN batao").
- If items are missing or incomplete, reply asking (e.g. "Kya bheja? Bolo ya voice note bhejo").
- If the user says "bas", "done", "ho gaya", "invoice banao" — treat collection as complete.
- Keep replies short, friendly, in Hinglish. Do not repeat already-collected info.
- Return null for extracted if intent is not INVOICE_REQUEST.
- Do NOT output anything except the JSON object."""


class IntentEngine:
    def __init__(self, anthropic_client: AsyncAnthropic | None = None):
        self._client = anthropic_client or AsyncAnthropic(api_key=settings.anthropic_api_key)

    async def process(self, history: list[MessageObject]) -> IntentResult:
        messages = [
            {"role": m.role, "content": m.content}
            for m in history
        ]

        response = await self._client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=512,
            system=SYSTEM_PROMPT,
            messages=messages,
        )

        raw = response.content[0].text.strip()
        # Strip markdown code fences if Claude wraps in ```json
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        data = json.loads(raw)
        return _parse_result(data)


def _parse_result(data: dict) -> IntentResult:
    intent = data.get("intent", "UNCLEAR")
    is_complete = data.get("is_complete", False)
    reply = data.get("reply")

    extracted = None
    if data.get("extracted"):
        raw_items = data["extracted"].get("items", [])
        items = [
            InvoiceItem(
                name=i["name"],
                qty=float(i.get("qty", 0)),
                unit=i.get("unit", "pcs"),
                rate=float(i.get("rate", 0)),
            )
            for i in raw_items
        ]
        extracted = ExtractedInvoiceData(
            buyer_gstin=data["extracted"].get("buyer_gstin"),
            items=items,
        )

    return IntentResult(
        intent=intent,
        is_complete=is_complete,
        extracted=extracted,
        reply=reply,
    )
