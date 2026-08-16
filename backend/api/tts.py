"""
tts.py – Text-to-Speech API for Qanoon Agahi.

Uses Microsoft Edge TTS (edge-tts) for high-quality neural voice synthesis.
Supports English, Urdu, and Hindi with automatic language detection.
"""

from __future__ import annotations

import logging
import tempfile
import os
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

from api.middleware import get_current_user

# ── Logging ──────────────────────────────────────────────────────────────────
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tts", tags=["Text-to-Speech"])


# ── Voice Mapping ────────────────────────────────────────────────────────────
LANGUAGE_DEFAULTS = {
    "urdu_script": "ur-PK-UzmaNeural",
    "roman_urdu": "ur-PK-UzmaNeural",
    "english": "en-US-JennyNeural",
}

# Valid rate pattern: +0%, -20%, +30%, etc.
_RATE_PATTERN = re.compile(r'^[+-]\d{1,3}%$')


# ── Request Model ────────────────────────────────────────────────────────────
class TTSRequest(BaseModel):
    text: str
    language: Optional[str] = "english"
    voice: Optional[str] = None
    rate: Optional[str] = "+0%"


# ── Routes ───────────────────────────────────────────────────────────────────

@router.post("/speak")
async def speak(
    request: TTSRequest,
    current_user=Depends(get_current_user),
):
    """Convert text to speech and return an MP3 audio file."""
    import edge_tts

    if not request.text or not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    text = request.text[:3000]
    voice = request.voice or LANGUAGE_DEFAULTS.get(request.language, "en-US-JennyNeural")

    # Sanitize rate — must match pattern like "+0%", "-20%", "+30%"
    rate = request.rate or "+0%"
    if not _RATE_PATTERN.match(rate):
        rate = "+0%"

    logger.info(
        "TTS request from %s: voice=%s, lang=%s, rate=%s, text_len=%d",
        current_user.email, voice, request.language, rate, len(text),
    )

    # Generate audio to a temporary file
    tmp_path = tempfile.mktemp(suffix=".mp3")

    try:
        communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
        await communicate.save(tmp_path)

        file_size = os.path.getsize(tmp_path)
        logger.info("TTS audio generated: %d bytes at %s", file_size, tmp_path)

        # Return the audio file, delete temp file after response is sent
        return FileResponse(
            path=tmp_path,
            media_type="audio/mpeg",
            filename="tts_response.mp3",
            background=BackgroundTask(lambda: os.unlink(tmp_path) if os.path.exists(tmp_path) else None),
        )
    except Exception as exc:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        logger.error("TTS generation failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"TTS generation failed: {str(exc)}")


@router.get("/voices")
async def list_voices(current_user=Depends(get_current_user)):
    """List available TTS voices, filtered to the most useful ones."""
    import edge_tts

    try:
        all_voices = await edge_tts.list_voices()
    except Exception as exc:
        logger.error("Failed to list voices: %s", exc)
        # Return defaults if the API is unreachable
        return {
            "voices": [
                {"name": "ur-PK-UzmaNeural", "display_name": "Uzma (Urdu Female)", "language": "ur-PK", "gender": "Female"},
                {"name": "ur-PK-AsadNeural", "display_name": "Asad (Urdu Male)", "language": "ur-PK", "gender": "Male"},
                {"name": "en-US-JennyNeural", "display_name": "Jenny (English Female)", "language": "en-US", "gender": "Female"},
                {"name": "en-US-GuyNeural", "display_name": "Guy (English Male)", "language": "en-US", "gender": "Male"},
                {"name": "hi-IN-SwaraNeural", "display_name": "Swara (Hindi Female)", "language": "hi-IN", "gender": "Female"},
            ],
            "defaults": LANGUAGE_DEFAULTS,
        }

    relevant_langs = {"ur-PK", "en-US", "en-GB", "hi-IN", "ar-SA"}
    filtered = [
        {
            "name": v["ShortName"],
            "display_name": v["FriendlyName"],
            "language": v["Locale"],
            "gender": v["Gender"],
        }
        for v in all_voices
        if v["Locale"] in relevant_langs
    ]

    return {
        "voices": filtered,
        "defaults": LANGUAGE_DEFAULTS,
    }
