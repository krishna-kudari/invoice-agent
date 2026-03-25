"""
Image normalizer — downloads WhatsApp image, sends to Claude Vision.
Extracts items/quantities/prices from handwritten chits or printed bills.
"""
import base64
import httpx
from anthropic import AsyncAnthropic
from app.config import settings

EXTRACTION_PROMPT = """This image is from a small Indian kirana (grocery) store.
Extract all items, quantities, units, and prices visible in the image.
Return ONLY a plain text list in this format:
<item name> <quantity><unit> @ <rate> per <unit>
Example:
Basmati Rice 50kg @ 850 per kg
Sunflower Oil 20L @ 120 per L
If you cannot read a value clearly, write "?" for that field.
Do not add any other text."""


async def extract_image_text(media_id: str) -> str:
    image_bytes = await _download_whatsapp_media(media_id)
    return await _claude_vision_extract(image_bytes)


async def _download_whatsapp_media(media_id: str) -> bytes:
    headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}"}
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"https://graph.facebook.com/v19.0/{media_id}",
            headers=headers,
        )
        resp.raise_for_status()
        url = resp.json()["url"]
        img_resp = await client.get(url, headers=headers)
        img_resp.raise_for_status()
        return img_resp.content


async def _claude_vision_extract(image_bytes: bytes) -> str:
    client = AsyncAnthropic(api_key=settings.anthropic_api_key)
    b64 = base64.standard_b64encode(image_bytes).decode()

    msg = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=512,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/jpeg",
                        "data": b64,
                    },
                },
                {"type": "text", "text": EXTRACTION_PROMPT},
            ],
        }],
    )
    return msg.content[0].text.strip()
