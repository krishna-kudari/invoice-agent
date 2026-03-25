"""
Audio normalizer — downloads WhatsApp audio and transcribes via Whisper.

WhatsApp sends: { type: "audio", audio: { id: "wamid.xxx" } }
Flow:
  1. Download audio bytes from WhatsApp CDN using media_id
  2. Send to OpenAI Whisper with language hint "hi" (Hindi/Hinglish)
  3. Return transcript string
"""
import httpx
from openai import AsyncOpenAI
from app.config import settings


async def transcribe_audio(media_id: str) -> str:
    audio_bytes = await _download_whatsapp_media(media_id)
    return await _whisper_transcribe(audio_bytes)


async def _download_whatsapp_media(media_id: str) -> bytes:
    headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}"}
    # Step 1: get the CDN URL
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"https://graph.facebook.com/v19.0/{media_id}",
            headers=headers,
        )
        resp.raise_for_status()
        url = resp.json()["url"]

        # Step 2: download the actual audio bytes
        audio_resp = await client.get(url, headers=headers)
        audio_resp.raise_for_status()
        return audio_resp.content


async def _whisper_transcribe(audio_bytes: bytes) -> str:
    client = AsyncOpenAI(api_key=settings.openai_api_key)
    # Whisper requires a file-like with a name for format detection
    import io
    audio_file = io.BytesIO(audio_bytes)
    audio_file.name = "voice.ogg"  # WhatsApp sends ogg/opus

    transcription = await client.audio.transcriptions.create(
        model="whisper-1",
        file=audio_file,
        language="hi",  # Hindi — also handles code-switched Hinglish
    )
    return transcription.text.strip()
