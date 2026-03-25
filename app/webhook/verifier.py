"""
WhatsApp webhook verification (GET request).
Meta sends: hub.mode=subscribe, hub.verify_token, hub.challenge
We must echo back hub.challenge if the token matches.
"""
from fastapi import Request, HTTPException
from app.config import settings


async def verify_webhook(request: Request) -> str:
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == settings.whatsapp_verify_token:
        return challenge

    raise HTTPException(status_code=403, detail="Verification failed")
