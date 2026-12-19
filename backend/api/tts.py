"""
tts.py – 100% Offline Local Text-to-Speech API for Qanoon Agahi.

Engines (zero cloud calls, 100% air-gapped):
  - English:     Kokoro-82M ONNX (CPU-only, ~4x faster than real-time, natural voices)
  - Urdu script: Orpheus-Urdu-TTS-Zia-Mohyeddin (GGUF via Ollama) + local SNAC 24 kHz decoder (CPU)
  - Roman Urdu:  Transliterated locally to Urdu script via configured LLM -> Orpheus-Urdu
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import re
import threading
import urllib.request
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

# ── Local Model Paths & Constants ────────────────────────────────────────────
_BACKEND_DIR = Path(__file__).resolve().parent.parent
_TTS_MODELS_DIR = _BACKEND_DIR / "models" / "tts"
_KOKORO_DIR = _TTS_MODELS_DIR / "kokoro"
_SNAC_DIR = _TTS_MODELS_DIR / "snac_24khz"
_ORPHEUS_OLLAMA_MODEL = "hf.co/mradermacher/Orpheus-Urdu-TTS-Zia-Mohyeddin-GGUF:Q4_K_M"
_OLLAMA_GENERATE_URL = "http://127.0.0.1:11434/api/generate"

LOCAL_VOICES = {
    "kokoro-af-heart": {
        "name": "kokoro-af-heart",
        "display_name": "Heart (English US Female · Offline)",
        "language": "en-US",
        "gender": "Female",
        "engine": "kokoro",
        "kokoro_voice": "af_heart",
        "kokoro_lang": "en-us",
    },
    "kokoro-bm-george": {
        "name": "kokoro-bm-george",
        "display_name": "George (English UK Male · Offline)",
        "language": "en-GB",
        "gender": "Male",
        "engine": "kokoro",
        "kokoro_voice": "bm_george",
        "kokoro_lang": "en-gb",
    },
    "orpheus-urdu-zia": {
        "name": "orpheus-urdu-zia",
        "display_name": "Zia (Pakistani Urdu · Offline)",
        "language": "ur-PK",
        "gender": "Male",
        "engine": "orpheus",
    },
}

LANGUAGE_DEFAULTS = {
    "urdu_script": "orpheus-urdu-zia",
    "roman_urdu": "orpheus-urdu-zia",
    "english": "kokoro-af-heart",
}

_RATE_PATTERN = re.compile(r"^([+-])(\d{1,3})%$")
_URDU_SCRIPT_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?۔])\s+|\n+")
_CUSTOM_TOKEN_RE = re.compile(r"<custom_token_(\d+)>")

# ── Thread-safe Lazy Model Caches (CPU-only) ─────────────────────────────────
_kokoro_instance = None
_snac_model = None
_cache_lock = threading.Lock()


def _load_kokoro():
    """Load and cache Kokoro-82M ONNX model on CPU (offline, zero VRAM)."""
    global _kokoro_instance
    with _cache_lock:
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


def _load_snac():
    """Load and cache local SNAC 24 kHz audio codec decoder on CPU (offline)."""
    global _snac_model
    with _cache_lock:
        if _snac_model is not None:
            return _snac_model
        if not _SNAC_DIR.exists() or not (_SNAC_DIR / "config.json").exists():
            raise FileNotFoundError(f"SNAC 24kHz decoder not found in {_SNAC_DIR}.")
        from snac import SNAC
        logger.info("Loading offline SNAC 24kHz decoder from %s (CPU)…", _SNAC_DIR)
        _snac_model = SNAC.from_pretrained(str(_SNAC_DIR)).to("cpu").eval()
        logger.info("SNAC 24kHz decoder ready.")
        return _snac_model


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


def _chunk_text(text: str, max_chars: int = 180) -> list[str]:
    """Split text into natural sentence chunks for fast, clean synthesis."""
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


# ── Roman Urdu → Urdu Script Transliteration (via local Ollama LLM) ──────────
_TRANSLIT_PROMPT = """Convert Pakistani Roman Urdu text into accurate Urdu script (اردو) for text-to-speech.

Rules:
1. Convert every Roman Urdu word into natural, properly spelled Urdu script (e.g., "aapko" → "آپ کو", "qanoon" → "قانون", "waqeel" → "وکیل", "adalat" → "عدالت").
2. Convert short English legal acronyms into natural Urdu phonetics (e.g., "FIR" → "ایف آئی آر", "PECA" → "پیکا", "CNIC" → "شناختی کارڈ").
3. Preserve the EXACT meaning and sentence structure. Do NOT summarize, skip sentences, or add commentary.
4. Output ONLY the Urdu script text. Nothing else."""


def _transliterate_roman_urdu(text: str) -> str | None:
    """Convert Roman Urdu text to Urdu script using the configured local LLM."""
    try:
        import ollama
        from config import get_config

        cfg = get_config()
        model = cfg.LLM_MODEL
        num_ctx = cfg.LLM_NUM_CTX
    except Exception as exc:
        logger.warning("Cannot load Ollama/config for Roman Urdu transliteration: %s", exc)
        return None

    try:
        kwargs = {
            "model": model,
            "messages": [
                {"role": "system", "content": _TRANSLIT_PROMPT},
                {"role": "user", "content": text},
            ],
            "options": {
                "temperature": 0.0,
                "num_predict": max(256, min(2048, len(text) * 2)),
                "num_ctx": num_ctx,
            },
        }
        if model.startswith(("gemma4", "qwen3")):
            kwargs["think"] = False
        resp = ollama.chat(**kwargs)
        out = resp["message"]["content"].strip()
        if out and _URDU_SCRIPT_RE.search(out):
            logger.info("Transliterated Roman Urdu -> Urdu script (%d -> %d chars)", len(text), len(out))
            return out
    except Exception as exc:
        logger.warning("Roman Urdu transliteration failed (%s).", exc)
    return None


# ── Orpheus-Urdu Synthesis (Ollama GGUF + local SNAC 24 kHz decoder) ─────────
def _decode_orpheus_tokens(raw_text: str, snac_model) -> np.ndarray | None:
    """Convert Orpheus <custom_token_X> output into a 24 kHz mono float32 waveform."""
    import torch

    raw_nums = _CUSTOM_TOKEN_RE.findall(raw_text)
    ids: list[int] = []
    for raw in raw_nums:
        val = int(raw)
        if val < 10:
            continue
        code = val - 10 - ((len(ids) % 7) * 4096)
        if 0 <= code < 4096:
            ids.append(code)

    n_frames = len(ids) // 7
    if n_frames == 0:
        return None

    ids = ids[: n_frames * 7]
    c0, c1, c2 = [], [], []
    for j in range(n_frames):
        i = 7 * j
        c0.append(ids[i])
        c1.extend([ids[i + 1], ids[i + 4]])
        c2.extend([ids[i + 2], ids[i + 3], ids[i + 5], ids[i + 6]])

    with torch.inference_mode():
        audio = snac_model.decode([
            torch.tensor([c0], dtype=torch.int32),
            torch.tensor([c1], dtype=torch.int32),
            torch.tensor([c2], dtype=torch.int32),
        ])
    return audio.squeeze().cpu().numpy().astype(np.float32)


def _synthesize_orpheus_urdu_wav(text: str) -> bytes:
    """Synthesize natural Pakistani Urdu speech offline via Orpheus-Urdu + SNAC."""
    snac_model = _load_snac()
    sr = 24000
    pause = np.zeros(int(sr * 0.16), dtype=np.float32)
    chunks = _chunk_text(text, max_chars=180)
    if not chunks:
        raise ValueError("Text contains no speakable content.")

    # Cap total chunks to keep interactive response latency reasonable
    chunks = chunks[:8]
    segments: list[np.ndarray] = []

    for chunk in chunks:
        prompt = f"<custom_token_3>{chunk}<|eot_id|><custom_token_4><custom_token_5><custom_token_1>"
        payload = json.dumps({
            "model": _ORPHEUS_OLLAMA_MODEL,
            "prompt": prompt,
            "raw": True,
            "stream": False,
            "keep_alive": "5m",
            "options": {
                "temperature": 0.6,
                "top_p": 0.9,
                "repeat_penalty": 1.1,
                "num_predict": 1200,
                "num_ctx": 2048,
                "stop": ["<custom_token_2>", "<|eot_id|>"],
            },
        }).encode("utf-8")

        req = urllib.request.Request(
            _OLLAMA_GENERATE_URL,
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=180) as r:
            data = json.loads(r.read())

        raw_out = data.get("response", "")
        audio = _decode_orpheus_tokens(raw_out, snac_model)
        if audio is not None and audio.size > 0:
            segments.append(audio)
            segments.append(pause)

    if not segments:
        raise ValueError("Orpheus-Urdu did not produce valid audio tokens.")

    combined = np.concatenate(segments)
    peak = float(np.max(np.abs(combined)))
    if peak > 0:
        combined = combined / max(peak, 1.0)
    pcm16 = np.clip(combined * 32767.0, -32768.0, 32767.0).astype(np.int16)

    buf = io.BytesIO()
    wavfile.write(buf, sr, pcm16)
    return buf.getvalue()


def _synthesize_wav_bytes(text: str, voice_id: str, speaking_rate: float) -> bytes:
    """Synthesize speech fully offline and return 16-bit PCM WAV bytes."""
    voice_info = LOCAL_VOICES.get(voice_id)
    if not voice_info:
        raise FileNotFoundError(f"Unknown local voice: {voice_id}")

    if voice_info["engine"] == "kokoro":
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

    return _synthesize_orpheus_urdu_wav(text)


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
    """Convert text to speech locally (100% offline) and return WAV audio."""
    if not request.text or not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    text = request.text[:1500]
    has_urdu_script = bool(_URDU_SCRIPT_RE.search(text))

    # For Roman Urdu, transliterate locally to Urdu script so Orpheus-Urdu
    # speaks with authentic Pakistani Urdu pronunciation.
    if (
        not has_urdu_script
        and request.language == "roman_urdu"
        and request.voice not in ("kokoro-af-heart", "kokoro-bm-george")
    ):
        transliterated = await asyncio.to_thread(_transliterate_roman_urdu, text)
        if transliterated:
            text = transliterated
            has_urdu_script = True

    # Route Urdu script to Orpheus-Urdu; English to Kokoro-82M
    if has_urdu_script:
        voice_id = "orpheus-urdu-zia"
    elif request.voice in LOCAL_VOICES:
        voice_id = request.voice
    else:
        voice_id = LANGUAGE_DEFAULTS.get(request.language or "english", "kokoro-af-heart")

    # Fallback: if Roman Urdu transliteration failed and voice resolved to Orpheus, use Kokoro
    if voice_id == "orpheus-urdu-zia" and not has_urdu_script:
        voice_id = "kokoro-af-heart"

    speaking_rate = _parse_speaking_rate(request.rate)

    logger.info(
        "Offline TTS request from %s: voice=%s, lang=%s, rate=%.2f, text_len=%d",
        current_user.email, voice_id, request.language, speaking_rate, len(text),
    )

    try:
        wav_bytes = await asyncio.to_thread(_synthesize_wav_bytes, text, voice_id, speaking_rate)
    except FileNotFoundError as exc:
        logger.error("Offline TTS model missing: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error("Offline TTS generation failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Offline TTS generation failed: {exc}")

    logger.info("Offline TTS audio generated: %d bytes (WAV, in-memory)", len(wav_bytes))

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
    """List locally available offline TTS voices (zero network calls)."""
    voices = []
    for v in LOCAL_VOICES.values():
        if v["engine"] == "kokoro":
            available = (_KOKORO_DIR / "kokoro-v1.0.onnx").exists()
        else:
            available = (_SNAC_DIR / "config.json").exists()
        voices.append({
            "name": v["name"],
            "display_name": v["display_name"],
            "language": v["language"],
            "gender": v["gender"],
            "offline": True,
            "available": available,
        })

    return {
        "voices": voices,
        "defaults": LANGUAGE_DEFAULTS,
        "offline": True,
    }
