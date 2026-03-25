from __future__ import annotations
from datetime import datetime
from typing import Literal
from pydantic import BaseModel


class MessageObject(BaseModel):
    role: Literal["user", "assistant"]
    type: Literal["text", "audio", "image"]
    content: str  # normalized text (transcribed/extracted for audio/image)
    raw_media_id: str | None = None  # WhatsApp media_id for non-text
    timestamp: datetime = None

    def model_post_init(self, __context):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow()


class InvoiceItem(BaseModel):
    name: str
    qty: float
    unit: str
    rate: float  # per unit, pre-tax


class ExtractedInvoiceData(BaseModel):
    buyer_gstin: str | None = None
    items: list[InvoiceItem] = []


class IntentResult(BaseModel):
    intent: Literal["INVOICE_REQUEST", "GREETING", "UNCLEAR", "OUT_OF_SCOPE"]
    is_complete: bool = False
    extracted: ExtractedInvoiceData | None = None
    reply: str | None = None  # message to send back if not complete
