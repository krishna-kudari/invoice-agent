"""
Tests for multi-modal normalizers.
Audio and image tests mock the external APIs.
"""
import pytest
from unittest.mock import AsyncMock, patch
from app.normalizer.text import normalize_text


# ── Text normalizer ──────────────────────────────────────────────────────────

def test_normalize_text_strips_whitespace():
    assert normalize_text("  hello world  ") == "hello world"


def test_normalize_text_passthrough():
    assert normalize_text("invoice chahiye") == "invoice chahiye"


def test_normalize_text_empty():
    assert normalize_text("   ") == ""


# ── Audio normalizer ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_transcribe_audio_returns_text():
    with patch("app.normalizer.audio._download_whatsapp_media", new_callable=AsyncMock) as dl, \
         patch("app.normalizer.audio._whisper_transcribe", new_callable=AsyncMock) as wh:
        dl.return_value = b"fake_ogg_bytes"
        wh.return_value = "50 kilo basmati chawal"

        from app.normalizer.audio import transcribe_audio
        result = await transcribe_audio("media_id_abc")

        dl.assert_called_once_with("media_id_abc")
        wh.assert_called_once_with(b"fake_ogg_bytes")
        assert result == "50 kilo basmati chawal"


@pytest.mark.asyncio
async def test_transcribe_audio_handles_hinglish():
    with patch("app.normalizer.audio._download_whatsapp_media", new_callable=AsyncMock) as dl, \
         patch("app.normalizer.audio._whisper_transcribe", new_callable=AsyncMock) as wh:
        dl.return_value = b"audio_bytes"
        wh.return_value = "bhai 20 liter tel bheja 120 per liter"

        from app.normalizer.audio import transcribe_audio
        result = await transcribe_audio("media_id_xyz")
        assert "tel" in result or "liter" in result


# ── Image normalizer ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_extract_image_text():
    with patch("app.normalizer.image._download_whatsapp_media", new_callable=AsyncMock) as dl, \
         patch("app.normalizer.image._claude_vision_extract", new_callable=AsyncMock) as cv:
        dl.return_value = b"fake_jpeg_bytes"
        cv.return_value = "Basmati Rice 50kg @ 850 per kg\nSunflower Oil 20L @ 120 per L"

        from app.normalizer.image import extract_image_text
        result = await extract_image_text("img_media_id")

        dl.assert_called_once_with("img_media_id")
        cv.assert_called_once_with(b"fake_jpeg_bytes")
        assert "Basmati Rice" in result
        assert "Sunflower Oil" in result
