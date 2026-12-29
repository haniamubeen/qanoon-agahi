"""
tts.py – Fast Natural Text-to-Speech API for Qanoon Agahi.

Active voices:
  - English (100% offline):      Kokoro-82M ONNX (Heart US Female, George UK Male) — CPU, instant
  - Urdu / Roman Urdu (online):  Microsoft Edge Neural (Uzma Female, Asad Male) — crystal-clear
                                 Pakistani pronunciation; Roman Urdu is transliterated locally
                                 via Ollama LLM first and punctuation/digits are normalized.
"""

from __future__ import annotations

import asyncio
import io
import logging
import re
import threading
from pathlib import Path
from typing import Optional

import numpy as np
import scipy.io.wavfile as wavfile
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from api.middleware import get_current_user

# ── Logging ──────────────────────────────────────────────────────────────────
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tts", tags=["Text-to-Speech"])

# ── Local Model Paths ────────────────────────────────────────────────────────
_BACKEND_DIR = Path(__file__).resolve().parent.parent
_KOKORO_DIR = _BACKEND_DIR / "models" / "tts" / "kokoro"

LOCAL_VOICES = {
    "kokoro-af-heart": {
        "name": "kokoro-af-heart",
        "display_name": "Heart (English US Female)",
        "language": "en-US",
        "gender": "Female",
        "engine": "kokoro",
        "kokoro_voice": "af_heart",
        "kokoro_lang": "en-us",
        "offline": True,
    },
    "kokoro-bm-george": {
        "name": "kokoro-bm-george",
        "display_name": "George (English UK Male)",
        "language": "en-GB",
        "gender": "Male",
        "engine": "kokoro",
        "kokoro_voice": "bm_george",
        "kokoro_lang": "en-gb",
        "offline": True,
    },
    "edge-ur-uzma": {
        "name": "edge-ur-uzma",
        "display_name": "Uzma (Pakistani Urdu Female)",
        "language": "ur-PK",
        "gender": "Female",
        "engine": "edge",
        "edge_voice": "ur-PK-UzmaNeural",
        "offline": False,
    },
    "edge-ur-asad": {
        "name": "edge-ur-asad",
        "display_name": "Asad (Pakistani Urdu Male)",
        "language": "ur-PK",
        "gender": "Male",
        "engine": "edge",
        "edge_voice": "ur-PK-AsadNeural",
        "offline": False,
    },
}

LANGUAGE_DEFAULTS = {
    "urdu_script": "edge-ur-uzma",
    "roman_urdu": "edge-ur-uzma",
    "english": "kokoro-af-heart",
}

_RATE_PATTERN = re.compile(r"^([+-])(\d{1,3})%$")
_URDU_SCRIPT_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_URDU_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670]")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?۔])\s+|\n+")

# ── Thread-safe Kokoro Cache (CPU-only, zero VRAM) ───────────────────────────
_kokoro_instance = None
_kokoro_lock = threading.Lock()


def _load_kokoro():
    """Load and cache Kokoro-82M ONNX model on CPU (offline, zero VRAM)."""
    global _kokoro_instance
    with _kokoro_lock:
        if _kokoro_instance is not None:
            return _kokoro_instance
        onnx_path = _KOKORO_DIR / "kokoro-v1.0.onnx"
        voices_path = _KOKORO_DIR / "voices-v1.0.bin"
        if not onnx_path.exists() or not voices_path.exists():
            raise FileNotFoundError(f"Kokoro-82M files not found in {_KOKORO_DIR}.")
        from kokoro_onnx import Kokoro
        logger.info("Loading Kokoro-82M ONNX from %s (CPU)…", _KOKORO_DIR)
        _kokoro_instance = Kokoro(str(onnx_path), str(voices_path))
        logger.info("Kokoro-82M ready.")
        return _kokoro_instance


def _parse_speaking_rate(rate_str: str | None) -> float:
    """Convert UI rate strings like '+15%' / '-20%' into speed multiplier."""
    if not rate_str:
        return 1.0
    m = _RATE_PATTERN.match(rate_str.strip())
    if not m:
        return 1.0
    sign, pct = m.group(1), int(m.group(2))
    delta = (pct / 100.0) if sign == "+" else -(pct / 100.0)
    return max(0.6, min(1.6, 1.0 + delta))


def _chunk_text(text: str, max_chars: int = 360) -> list[str]:
    """Split text into natural sentence chunks for fast, smooth playback."""
    raw_parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(text.strip()) if p.strip()]
    chunks: list[str] = []
    current = ""
    for part in raw_parts:
        if len(current) + len(part) + 1 <= max_chars:
            current = f"{current} {part}".strip()
        else:
            if current:
                chunks.append(current)
            if len(part) <= max_chars:
                current = part
            else:
                words = part.split()
                buf = ""
                for w in words:
                    if len(buf) + len(w) + 1 <= max_chars:
                        buf = f"{buf} {w}".strip()
                    else:
                        if buf:
                            chunks.append(buf)
                        buf = w
                current = buf
    if current:
        chunks.append(current)
    return chunks


# ── Roman Urdu → Urdu Script Transliteration (Local Ollama LLM) ──────────────
_TRANSLIT_PROMPT = """Convert Pakistani Roman Urdu text into accurate, speech-friendly Urdu script (اردو) for text-to-speech.

Rules:
1. Convert every Roman Urdu word into natural, properly spelled Urdu script (e.g., "aapko" → "آپ کو", "qanoon" → "قانون", "waqeel" → "وکیل", "adalat" → "عدالت").
2. Convert English legal acronyms and terms into natural spoken Urdu phonetics (e.g., "FIR" → "ایف آئی آر", "PECA" → "پیکا", "CNIC" → "شناختی کارڈ").
3. Write numbers in natural spoken Urdu words where short (e.g., "14 din" → "چودہ دن", "Marhala 1" → "مرحلہ اول", "Marhala 2" → "مرحلہ دوم", "2025" → "دو ہزار پچیس").
4. Avoid symbols that hurt TTS flow: replace "/" with "یا", remove parentheses/brackets, and use simple commas/full stops (، ۔).
5. Preserve the EXACT meaning and sentence order. Do NOT summarize, skip sentences, or add commentary.
6. Output ONLY the clean Urdu script text. Nothing else."""


def _normalize_urdu_for_tts(text: str) -> str:
    """Strip noisy symbols/punctuation so Urdu TTS voices pronounce cleanly."""
    cleaned = _URDU_DIACRITICS_RE.sub("", text)
    cleaned = cleaned.replace("/", " یا ")
    cleaned = cleaned.replace("؛", "، ")
    cleaned = cleaned.replace(":", "، ")
    cleaned = re.sub(r"[()\[\]{}\"*#`]", " ", cleaned)
    cleaned = re.sub(r"\s+([،۔؟!])", r"\1", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned


def _transliterate_roman_urdu(text: str) -> str | None:
    """Convert Roman Urdu text to Urdu script using the configured local LLM.

    Retries once on transient Ollama cold-start / CUDA init 500 errors.
    """
    try:
        import ollama
        from config import get_config

        cfg = get_config()
        model = cfg.LLM_MODEL
    except Exception as exc:
        logger.warning("Cannot load Ollama/config for Roman Urdu transliteration: %s", exc)
        return None

    kwargs = {
        "model": model,
        "messages": [
            {"role": "system", "content": _TRANSLIT_PROMPT},
            {"role": "user", "content": text},
        ],
        "options": {
            "temperature": 0.0,
            "num_predict": max(180, min(1024, int(len(text) * 1.8))),
            "num_ctx": 2048,
        },
        "keep_alive": "5m",
    }
    if model.startswith(("gemma4", "qwen3")):
        kwargs["think"] = False

    for attempt in range(1, 3):
        try:
            resp = ollama.chat(**kwargs)
            out = resp["message"]["content"].strip()
            if out and _URDU_SCRIPT_RE.search(out):
                out = _normalize_urdu_for_tts(out)
                logger.info(
                    "Transliterated Roman Urdu -> Urdu script (%d -> %d chars, attempt %d)",
                    len(text), len(out), attempt,
                )
                return out
            logger.warning("Transliteration attempt %d returned no Urdu script.", attempt)
            return None
        except Exception as exc:
            err_lower = str(exc).lower()
            is_transient = "500" in err_lower or "cuda" in err_lower or "llama-server" in err_lower
            if attempt == 1 and is_transient:
                logger.warning("Transient Ollama error during transliteration (%s); retrying once…", exc)
                continue
            logger.warning("Roman Urdu transliteration failed (%s).", exc)
            return None
    return None


# ── Synthesis Engines ────────────────────────────────────────────────────────
def _synthesize_kokoro_wav(text: str, voice_info: dict, speaking_rate: float) -> bytes:
    """Synthesize English speech offline via Kokoro-82M ONNX (CPU)."""
    kokoro = _load_kokoro()
    samples, sr = kokoro.create(
        text,
        voice=voice_info["kokoro_voice"],
        speed=speaking_rate,
        lang=voice_info["kokoro_lang"],
    )
    pcm16 = np.clip(samples * 32767.0, -32768.0, 32767.0).astype(np.int16)
    buf = io.BytesIO()
    wavfile.write(buf, sr, pcm16)
    return buf.getvalue()


async def _synthesize_edge_urdu_mp3(text: str, edge_voice: str, rate_str: str | None) -> bytes:
    """Synthesize crystal-clear Pakistani Urdu speech via edge-tts."""
    import edge_tts

    safe_rate = rate_str.strip() if rate_str and _RATE_PATTERN.match(rate_str.strip()) else "+0%"
    communicate = edge_tts.Communicate(text=text, voice=edge_voice, rate=safe_rate)
    audio_data = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_data.extend(chunk["data"])
    if not audio_data:
        raise RuntimeError("Edge TTS returned empty audio.")
    return bytes(audio_data)


# ── Request Models & Voice Routing ───────────────────────────────────────────
class TTSRequest(BaseModel):
    text: str
    language: Optional[str] = "english"
    voice: Optional[str] = None
    rate: Optional[str] = "+0%"
    skip_translit: Optional[bool] = False


def _normalize_requested_voice(requested_voice: str | None) -> str | None:
    """Ignore stale/unknown voice IDs from old localStorage entries."""
    if requested_voice and requested_voice in LOCAL_VOICES:
        return requested_voice
    return None


def _is_urdu_voice(voice_id: str | None) -> bool:
    return bool(voice_id and voice_id in LOCAL_VOICES and LOCAL_VOICES[voice_id]["engine"] == "edge")


def _needs_transliteration(text: str, language: str | None, requested_voice: str | None) -> bool:
    """Return True whenever Roman Urdu text should be transliterated to Urdu script."""
    if _URDU_SCRIPT_RE.search(text):
        return False
    req_voice = _normalize_requested_voice(requested_voice)
    if req_voice in ("kokoro-af-heart", "kokoro-bm-george"):
        return False
    if _is_urdu_voice(req_voice):
        return True
    if language == "roman_urdu":
        return True
    try:
        from retrieval.prompt_engine import _detect_language
        if _detect_language(text) == "roman_urdu":
            return True
    except Exception:
        pass
    return False


def _resolve_voice(text: str, language: str | None, requested_voice: str | None) -> tuple[str, bool]:
    """Return (voice_id, has_urdu_script) for the given text & preference."""
    req_voice = _normalize_requested_voice(requested_voice)
    has_urdu_script = bool(_URDU_SCRIPT_RE.search(text))
    if has_urdu_script:
        if _is_urdu_voice(req_voice):
            return req_voice, True
        return LANGUAGE_DEFAULTS["urdu_script"], True
    if req_voice in ("kokoro-af-heart", "kokoro-bm-george"):
        return req_voice, False
    return LANGUAGE_DEFAULTS["english"], False


# ── Routes ───────────────────────────────────────────────────────────────────

@router.post("/prepare")
async def prepare_tts(
    request: TTSRequest,
    current_user=Depends(get_current_user),
):
    """Prepare sentence chunks once (including single Roman Urdu transliteration)."""
    if not request.text or not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    text = request.text[:1800]
    req_voice = _normalize_requested_voice(request.voice)
    wanted_translit = _needs_transliteration(text, request.language, req_voice)

    if wanted_translit:
        transliterated = await asyncio.to_thread(_transliterate_roman_urdu, text)
        if transliterated:
            text = transliterated
        else:
            logger.warning("Roman Urdu transliteration returned empty; refusing silent English fallback.")
            raise HTTPException(
                status_code=503,
                detail="Could not convert Roman Urdu to Urdu script right now. Ensure Ollama is running with gemma4:e4b and try again.",
            )

    voice_id, has_urdu_script = _resolve_voice(text, request.language, req_voice)
    if has_urdu_script:
        text = _normalize_urdu_for_tts(text)

    engine = LOCAL_VOICES[voice_id]["engine"]
    max_chunk = 360 if engine == "edge" else 220
    chunks = _chunk_text(text, max_chars=max_chunk)[:10]

    logger.info(
        "TTS prepare: req_voice=%s -> voice=%s (engine=%s, lang=%s, chunks=%d, translit=%s)",
        request.voice, voice_id, engine, request.language, len(chunks), wanted_translit,
    )
    return {
        "chunks": chunks,
        "voice": voice_id,
        "language": "urdu_script" if has_urdu_script else (request.language or "english"),
    }


@router.post("/cancel")
async def cancel_tts(current_user=Depends(get_current_user)):
    """No-op cancellation endpoint kept for frontend Stop button compatibility."""
    return {"cancelled": True}


@router.post("/speak")
async def speak(
    request: TTSRequest,
    current_user=Depends(get_current_user),
):
    """Convert text to speech (Kokoro offline for English, Uzma/Asad for Urdu)."""
    if not request.text or not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    text = request.text[:1800]
    req_voice = _normalize_requested_voice(request.voice)

    if not request.skip_translit and _needs_transliteration(text, request.language, req_voice):
        transliterated = await asyncio.to_thread(_transliterate_roman_urdu, text)
        if transliterated:
            text = transliterated
        else:
            raise HTTPException(
                status_code=503,
                detail="Could not convert Roman Urdu to Urdu script right now. Ensure Ollama is running with gemma4:e4b and try again.",
            )

    voice_id, has_urdu_script = _resolve_voice(text, request.language, req_voice)
    if has_urdu_script:
        text = _normalize_urdu_for_tts(text)

    voice_info = LOCAL_VOICES[voice_id]
    speaking_rate = _parse_speaking_rate(request.rate)

    logger.info(
        "TTS request from %s: voice=%s (engine=%s, offline=%s), lang=%s, rate=%.2f, text_len=%d",
        current_user.email, voice_id, voice_info["engine"], voice_info["offline"],
        request.language, speaking_rate, len(text),
    )

    if voice_info["engine"] == "edge":
        try:
            mp3_bytes = await _synthesize_edge_urdu_mp3(text, voice_info["edge_voice"], request.rate)
        except Exception as exc:
            logger.error("Edge TTS failed: %s", exc)
            raise HTTPException(
                status_code=503,
                detail=f"Urdu voice ({voice_info['display_name']}) failed — please check your internet connection.",
            )
        return Response(
            content=mp3_bytes,
            media_type="audio/mpeg",
            headers={
                "Content-Disposition": "inline; filename=tts_response.mp3",
                "Content-Length": str(len(mp3_bytes)),
                "Accept-Ranges": "bytes",
            },
        )

    try:
        wav_bytes = await asyncio.to_thread(_synthesize_kokoro_wav, text, voice_info, speaking_rate)
    except FileNotFoundError as exc:
        logger.error("Kokoro model missing: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error("Kokoro TTS generation failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"English TTS generation failed: {exc}")

    return Response(
        content=wav_bytes,
        media_type="audio/wav",
        headers={
            "Content-Disposition": "inline; filename=tts_response.wav",
            "Content-Length": str(len(wav_bytes)),
            "Accept-Ranges": "bytes",
        },
    )


@router.get("/voices")
async def list_voices(current_user=Depends(get_current_user)):
    """List available TTS voices (no external network calls)."""
    voices = []
    for v in LOCAL_VOICES.values():
        available = (_KOKORO_DIR / "kokoro-v1.0.onnx").exists() if v["engine"] == "kokoro" else True
        voices.append({
            "name": v["name"],
            "display_name": v["display_name"],
            "language": v["language"],
            "gender": v["gender"],
            "offline": v["offline"],
            "available": available,
        })

    return {
        "voices": voices,
        "defaults": LANGUAGE_DEFAULTS,
        "offline": False,
    }
