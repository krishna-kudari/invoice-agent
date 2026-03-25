"""
WhatsApp Business Cloud API client.
Sends text messages and document (PDF) attachments.
"""
from pathlib import Path
import httpx
from app.config import settings

WA_API_BASE = "https://graph.facebook.com/v19.0"


class WhatsAppClient:
    def __init__(self, http_client: httpx.AsyncClient | None = None):
        self._base_url = f"{WA_API_BASE}/{settings.whatsapp_phone_number_id}"
        self._headers = {
            "Authorization": f"Bearer {settings.whatsapp_access_token}",
            "Content-Type": "application/json",
        }
        self._http = http_client  # injected in tests; created lazily in prod

    async def send_text(self, phone: str, text: str) -> dict:
        payload = {
            "messaging_product": "whatsapp",
            "to": phone,
            "type": "text",
            "text": {"body": text},
        }
        return await self._post("/messages", payload)

    async def send_document(self, phone: str, file_path: Path, caption: str = "") -> dict:
        media_id = await self._upload_media(file_path)
        payload = {
            "messaging_product": "whatsapp",
            "to": phone,
            "type": "document",
            "document": {
                "id": media_id,
                "caption": caption,
                "filename": file_path.name,
            },
        }
        return await self._post("/messages", payload)

    async def _upload_media(self, file_path: Path) -> str:
        """Upload a file to the WhatsApp media API and return its media_id."""
        upload_url = f"{WA_API_BASE}/{settings.whatsapp_phone_number_id}/media"
        headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}"}
        async with httpx.AsyncClient() as client:
            with open(file_path, "rb") as f:
                resp = await client.post(
                    upload_url,
                    headers=headers,
                    files={"file": (file_path.name, f, "application/pdf")},
                    data={"messaging_product": "whatsapp"},
                )
                resp.raise_for_status()
                return resp.json()["id"]

    async def _post(self, path: str, payload: dict) -> dict:
        if self._http:
            resp = await self._http.post(
                f"{self._base_url}{path}",
                json=payload,
                headers=self._headers,
            )
        else:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self._base_url}{path}",
                    json=payload,
                    headers=self._headers,
                )
        resp.raise_for_status()
        return resp.json()
