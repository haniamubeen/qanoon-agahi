"""
tts.py – 100% Offline Local Text-to-Speech API for Qanoon Agahi.

Strictly air-gapped (ZERO cloud API calls):
  - English:     Kokoro-82M ONNX (CPU-only, ~4x faster than real-time, natural voices)
  - Urdu script: AI4Bharat Indic-Parler-TTS q4f16 ONNX + DAC 44.1 kHz (GPU CUDA via
                 onnxruntime-gpu + Ollama's bundled CUDA 13 DLLs, CPU fallback)
  - Roman Urdu:  Transliterated locally to clean Urdu script via configured Ollama LLM
                 -> synthesized offline by Indic-Parler-TTS (Zainab or Rohit)
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import os
import re
import sysconfig
import threading
import time
from pathlib import Path
from typing import Optional

import numpy as np
import scipy.io.wavfile as wavfile
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from api.middleware import get_current_user

# ── Logging ──────────────────────────────────────────────────────────────────
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tts", tags=["Text-to-Speech"])

# ── Local Model Paths ────────────────────────────────────────────────────────
_BACKEND_DIR = Path(__file__).resolve().parent.parent
_TTS_MODELS_DIR = _BACKEND_DIR / "models" / "tts"
_KOKORO_DIR = _TTS_MODELS_DIR / "kokoro"
_PARLER_DIR = _TTS_MODELS_DIR / "indic_parler"
_PARLER_DAC_PATH = _PARLER_DIR / "dac" / "onnx" / "decoder_model_fp16.onnx"

_PARLER_SR = 44100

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
    "indic-ur-zainab": {
        "name": "indic-ur-zainab",
        "display_name": "Zainab (Urdu Female)",
        "language": "ur-PK",
        "gender": "Female",
        "engine": "indic_parler",
        "speaker_desc": (
            "Zainab's voice is clear and natural with a moderate speed and pitch. "
            "The recording is of very high quality, with the speaker's voice sounding "
            "very close up and no background noise."
        ),
        "offline": True,
    },
    "indic-ur-rohit": {
        "name": "indic-ur-rohit",
        "display_name": "Rohit (Urdu Male)",
        "language": "ur-PK",
        "gender": "Male",
        "engine": "indic_parler",
        "speaker_desc": (
            "Rohit's voice is clear and natural with a moderate speed and pitch. "
            "The recording is of very high quality, with the speaker's voice sounding "
            "very close up and no background noise."
        ),
        "offline": True,
    },
}

LANGUAGE_DEFAULTS = {
    "urdu_script": "indic-ur-zainab",
    "roman_urdu": "indic-ur-zainab",
    "english": "kokoro-af-heart",
}

_RATE_PATTERN = re.compile(r"^([+-])(\d{1,3})%$")
_URDU_SCRIPT_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_URDU_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670]")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?۔])\s+|\n+")

# ── Thread-safe Lazy Model Caches ────────────────────────────────────────────
_kokoro_instance = None
_parler_bundle: dict | None = None
_desc_hidden_cache: dict[str, tuple[np.ndarray, np.ndarray]] = {}
_kokoro_lock = threading.Lock()
_parler_lock = threading.Lock()
_parler_cancel_gen = 0
_parler_gen_lock = threading.Lock()
_dlls_registered = False


def _next_parler_job_id() -> int:
    """Bump the active Parler job counter so any superseded/stopped job exits immediately."""
    global _parler_cancel_gen
    with _parler_gen_lock:
        _parler_cancel_gen += 1
        return _parler_cancel_gen


def _is_parler_cancelled(job_id: int) -> bool:
    with _parler_gen_lock:
        return job_id != _parler_cancel_gen


def _register_cuda_dlls() -> None:
    """Register bundled CUDA/cuDNN DLL folders (Ollama + pip nvidia packages)."""
    global _dlls_registered
    if _dlls_registered:
        return
    _dlls_registered = True

    candidate_dirs: list[Path] = []
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        candidate_dirs.append(Path(local_app) / "Programs" / "Ollama" / "lib" / "ollama" / "cuda_v13")
        candidate_dirs.append(Path(local_app) / "Programs" / "Ollama" / "lib" / "ollama" / "cuda_v12")

    try:
        sp = Path(sysconfig.get_paths()["purelib"])
        nv_dir = sp / "nvidia"
        if nv_dir.exists():
            candidate_dirs.extend(nv_dir.glob("*/bin"))
    except Exception:
        pass

    for d in candidate_dirs:
        if d.exists():
            os.environ["PATH"] = str(d) + os.pathsep + os.environ.get("PATH", "")
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(str(d))
                except OSError:
                    pass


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


def _load_parler():
    """Load and cache Indic-Parler-TTS q4f16 ONNX + DAC 44.1 kHz decoder."""
    global _parler_bundle
    if _parler_bundle is not None:
        return _parler_bundle

    required = [
        _PARLER_DIR / "config.json",
        _PARLER_DIR / "tokenizer.json",
        _PARLER_DIR / "text_encoder_q4f16.onnx",
        _PARLER_DIR / "decoder_model_q4f16.onnx",
        _PARLER_DIR / "decoder_with_past_model_q4f16.onnx",
        _PARLER_DAC_PATH,
    ]
    missing = [str(p) for p in required if not p.exists()]
    if missing:
        raise FileNotFoundError(
            "Indic-Parler-TTS offline files missing. Re-run download_model.py. Missing: "
            + ", ".join(missing)
        )

    _register_cuda_dlls()
    import onnxruntime as ort
    from tokenizers import Tokenizer

    if hasattr(ort, "preload_dlls"):
        try:
            ort.preload_dlls()
        except Exception as exc:
            logger.debug("ort.preload_dlls skipped: %s", exc)

    cfg = json.loads((_PARLER_DIR / "config.json").read_text(encoding="utf-8"))
    dec_cfg = cfg.get("decoder", {})
    num_codebooks = int(dec_cfg.get("num_codebooks", 9))
    pad_id = int(dec_cfg.get("pad_token_id", 1024))
    eos_id = int(dec_cfg.get("eos_token_id", 1024))
    bos_id = int(dec_cfg.get("bos_token_id", 1025))

    avail = ort.get_available_providers()
    providers = ["CUDAExecutionProvider", "CPUExecutionProvider"] if "CUDAExecutionProvider" in avail else ["CPUExecutionProvider"]

    sess_opts = ort.SessionOptions()
    sess_opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    sess_opts.log_severity_level = 3  # Suppress noisy DAC fp16 Conv fallback warnings
    if "CUDAExecutionProvider" in avail:
        providers = [
            ("CUDAExecutionProvider", {"cudnn_conv_algo_search": "DEFAULT"}),
            "CPUExecutionProvider",
        ]
    else:
        providers = ["CPUExecutionProvider"]

    t0 = time.perf_counter()
    tokenizer = Tokenizer.from_file(str(_PARLER_DIR / "tokenizer.json"))
    sess_enc = ort.InferenceSession(str(_PARLER_DIR / "text_encoder_q4f16.onnx"), sess_opts, providers=providers)
    sess_dec0 = ort.InferenceSession(str(_PARLER_DIR / "decoder_model_q4f16.onnx"), sess_opts, providers=providers)
    sess_dec = ort.InferenceSession(str(_PARLER_DIR / "decoder_with_past_model_q4f16.onnx"), sess_opts, providers=providers)
    sess_dac = ort.InferenceSession(str(_PARLER_DAC_PATH), sess_opts, providers=providers)

    dec_outs = [o.name for o in sess_dec.get_outputs()]
    active_providers = sess_dec.get_providers()
    use_cuda_iobind = "CUDAExecutionProvider" in active_providers
    if not use_cuda_iobind:
        logger.warning(
            "Indic-Parler-TTS is running on CPU (%s) — generation will be much slower than RTX/CUDA!",
            active_providers,
        )

    _parler_bundle = {
        "tokenizer": tokenizer,
        "sess_enc": sess_enc,
        "sess_dec0": sess_dec0,
        "sess_dec": sess_dec,
        "sess_dac": sess_dac,
        "dec0_out_names": [o.name for o in sess_dec0.get_outputs()],
        "dec_out_names": dec_outs,
        "dec_kv_indices": [i for i, n in enumerate(dec_outs) if ".decoder." in n],
        "num_codebooks": num_codebooks,
        "pad_id": pad_id,
        "eos_id": eos_id,
        "bos_id": bos_id,
        "active_providers": active_providers,
        "use_cuda_iobind": use_cuda_iobind,
    }
    logger.info(
        "Indic-Parler-TTS loaded in %.2fs (providers=%s, cuda_iobind=%s)",
        time.perf_counter() - t0,
        active_providers,
        use_cuda_iobind,
    )
    return _parler_bundle


def _unload_ollama_vram() -> None:
    """Unload active Ollama models before GPU TTS runs so 6 GB VRAM never OOMs/falls back to CPU."""
    import urllib.request

    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=3) as resp:
            ps_data = json.loads(resp.read())
        for m in ps_data.get("models", []):
            name = m.get("name") or m.get("model")
            if not name:
                continue
            payload = json.dumps({"model": name, "keep_alive": 0}).encode("utf-8")
            req = urllib.request.Request(
                "http://127.0.0.1:11434/api/generate",
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=5) as _:
                pass
            logger.info("Released Ollama model '%s' from VRAM before Indic-Parler-TTS.", name)
    except Exception:
        # Ollama may not be running or no model is loaded — safe to ignore
        pass


def _encode_parler_text(tokenizer, text: str) -> np.ndarray:
    """Encode text with the shared LlamaTokenizerFast and append EOS=1 if needed."""
    ids = list(tokenizer.encode(text).ids)
    if not ids or ids[-1] != 1:
        ids.append(1)
    return np.array([ids], dtype=np.int64)


def _get_speaker_hidden(bundle: dict, voice_id: str, speaker_desc: str) -> tuple[np.ndarray, np.ndarray]:
    """Encode and cache the speaker description hidden states once per voice."""
    cached = _desc_hidden_cache.get(voice_id)
    if cached is not None:
        return cached
    desc_ids = _encode_parler_text(bundle["tokenizer"], speaker_desc)
    desc_mask = np.ones_like(desc_ids, dtype=np.int64)
    enc_hidden = bundle["sess_enc"].run(
        None,
        {"input_ids": desc_ids, "attention_mask": desc_mask},
    )[0]
    _desc_hidden_cache[voice_id] = (enc_hidden, desc_mask)
    return enc_hidden, desc_mask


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


def _chunk_text(text: str, max_chars: int = 120) -> list[str]:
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


# ── Roman Urdu → Urdu Script Transliteration (100% Local Ollama LLM) ─────────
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
        "keep_alive": "2m",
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


# ── Indic-Parler-TTS Synthesis (100% Offline ONNX + DAC 44.1 kHz) ────────────
def _sample_codebooks(
    step_logits: np.ndarray,
    rng: np.random.Generator,
    eos_id: int,
    num_codebooks: int,
    allow_eos: bool = True,
    temp: float = 0.7,
    top_k: int = 30,
) -> np.ndarray:
    """Sample one AR step across all 9 DAC codebooks (valid range: 0..eos_id or 0..eos_id-1)."""
    upper = eos_id + 1 if allow_eos else eos_id
    x = step_logits[:, :upper].astype(np.float64)
    if temp <= 0:
        return np.argmax(x, axis=-1).astype(np.int64)
    x = x / temp
    out_ids = np.zeros(num_codebooks, dtype=np.int64)
    for k in range(num_codebooks):
        row = x[k]
        if top_k < row.shape[0]:
            thresh = np.partition(row, -top_k)[-top_k]
            row = np.where(row >= thresh, row, -1e9)
        row = row - np.max(row)
        p = np.exp(row)
        p /= np.sum(p)
        out_ids[k] = rng.choice(row.shape[0], p=p)
    return out_ids


def _synthesize_parler_chunk_iobind(
    bundle: dict,
    voice_id: str,
    speaker_desc: str,
    chunk: str,
    job_id: int | None = None,
) -> np.ndarray:
    """Zero-copy GPU IOBinding path (~2.8x faster than CPU-copied KV cache)."""
    import onnxruntime as ort

    num_cb = bundle["num_codebooks"]
    eos_id = bundle["eos_id"]
    bos_id = bundle["bos_id"]
    dec0_outs = bundle["dec0_out_names"]
    dec_outs = bundle["dec_out_names"]
    dec_kv_indices = bundle["dec_kv_indices"]
    sess_dec0 = bundle["sess_dec0"]
    sess_dec = bundle["sess_dec"]

    enc_hidden, desc_mask = _get_speaker_hidden(bundle, voice_id, speaker_desc)
    desc_mask_ov = ort.OrtValue.ortvalue_from_numpy(desc_mask, "cuda", 0)
    prompt_ids = _encode_parler_text(bundle["tokenizer"], chunk)
    prompt_mask = np.ones_like(prompt_ids, dtype=np.int64)
    prompt_len = prompt_ids.shape[1]

    max_steps = min(650, max(200, int(len(chunk) * 6.8)))
    min_steps = min(80, max(35, len(chunk)))
    codec_bos = np.full((1, num_cb, 1), bos_id, dtype=np.int64)

    io0 = sess_dec0.io_binding()
    io0.bind_ortvalue_input("codec_input_ids", ort.OrtValue.ortvalue_from_numpy(codec_bos, "cuda", 0))
    io0.bind_ortvalue_input("prompt_input_ids", ort.OrtValue.ortvalue_from_numpy(prompt_ids, "cuda", 0))
    io0.bind_ortvalue_input("prompt_attention_mask", ort.OrtValue.ortvalue_from_numpy(prompt_mask, "cuda", 0))
    io0.bind_ortvalue_input("encoder_hidden_states", ort.OrtValue.ortvalue_from_numpy(enc_hidden, "cuda", 0))
    io0.bind_ortvalue_input("encoder_attention_mask", desc_mask_ov)
    for out_name in dec0_outs:
        io0.bind_output(out_name, "cuda", 0)

    t0 = time.perf_counter()
    sess_dec0.run_with_iobinding(io0)
    out0_vals = io0.get_outputs()
    logits_ov = out0_vals[0]
    static_enc_kv = {
        name.replace("present.", "past_key_values."): val
        for name, val in zip(dec0_outs[1:], out0_vals[1:])
        if ".encoder." in name
    }
    dyn_dec_kv = {
        name.replace("present.", "past_key_values."): val
        for name, val in zip(dec0_outs[1:], out0_vals[1:])
        if ".decoder." in name
    }
    del out0_vals, io0

    io = sess_dec.io_binding()
    io.bind_ortvalue_input("encoder_attention_mask", desc_mask_ov)
    for k, v in static_enc_kv.items():
        io.bind_ortvalue_input(k, v)
    # Always bind in exact dec_outs order (logits at 0, then dec_outs[1:])
    io.bind_output("logits", "cuda", 0)
    for out_name in dec_outs[1:]:
        if ".encoder." in out_name:
            io.bind_ortvalue_output(out_name, static_enc_kv[out_name.replace("present.", "past_key_values.")])
        else:
            io.bind_output(out_name, "cuda", 0)

    rng = np.random.default_rng(42)
    generated = np.full((num_cb, max_steps), eos_id, dtype=np.int64)
    eos_seen_at: list[int | None] = [None] * num_cb
    cur_step = 0
    past_len = prompt_len + 1
    full_mask_buf = np.ones((1, past_len + max_steps + 2), dtype=np.int64)
    pos_buf = np.array([0], dtype=np.int64)
    codec_buf = np.zeros((1, num_cb, 1), dtype=np.int64)

    for step in range(max_steps):
        if job_id is not None and _is_parler_cancelled(job_id):
            del dyn_dec_kv, static_enc_kv, logits_ov, io
            logger.info("Indic-Parler job %d cancelled at step %d/%d", job_id, step, max_steps)
            raise RuntimeError("TTS job cancelled")

        last_logits = logits_ov.numpy()[:, -1, :]
        raw_next = _sample_codebooks(last_logits, rng, eos_id, num_cb, allow_eos=(step >= min_steps), temp=0.7, top_k=30)

        next_tokens = np.zeros(num_cb, dtype=np.int64)
        for k in range(num_cb):
            if step < k:
                next_tokens[k] = bos_id
            elif eos_seen_at[k] is not None:
                next_tokens[k] = eos_id
            elif k > 0 and eos_seen_at[k - 1] is not None and (step - eos_seen_at[k - 1]) >= 1:
                next_tokens[k] = eos_id
                eos_seen_at[k] = step
            else:
                tok_k = int(raw_next[k])
                if tok_k == eos_id:
                    eos_seen_at[k] = step
                next_tokens[k] = tok_k

        generated[:, step] = next_tokens
        cur_step = step + 1
        if all(e is not None for e in eos_seen_at):
            break

        full_t = past_len + 1
        codec_buf[0, :, 0] = next_tokens
        pos_buf[0] = past_len
        io.bind_ortvalue_input("codec_input_ids", ort.OrtValue.ortvalue_from_numpy(codec_buf, "cuda", 0))
        io.bind_ortvalue_input("attention_mask", ort.OrtValue.ortvalue_from_numpy(full_mask_buf[:, :full_t], "cuda", 0))
        io.bind_ortvalue_input("cache_position", ort.OrtValue.ortvalue_from_numpy(pos_buf, "cuda", 0))
        for k, v in dyn_dec_kv.items():
            io.bind_ortvalue_input(k, v)
        io.bind_output("logits", "cuda", 0)
        for idx in dec_kv_indices:
            io.bind_output(dec_outs[idx], "cuda", 0)

        sess_dec.run_with_iobinding(io)
        out_vals = io.get_outputs()
        logits_ov = out_vals[0]
        new_dyn = {
            dec_outs[idx].replace("present.", "past_key_values."): out_vals[idx]
            for idx in dec_kv_indices
        }
        del dyn_dec_kv, out_vals
        dyn_dec_kv = new_dyn
        past_len = full_t

    del dyn_dec_kv, static_enc_kv, logits_ov, io
    ar_dt = time.perf_counter() - t0
    valid_len = eos_seen_at[0] if eos_seen_at[0] is not None else max(0, cur_step - num_cb)
    valid_len = min(valid_len, max(0, cur_step - num_cb))
    if valid_len <= 0:
        raise ValueError("Indic-Parler-TTS generated no valid audio frames.")

    codes = np.zeros((1, num_cb, valid_len), dtype=np.int64)
    for k in range(num_cb):
        codes[0, k, :] = np.clip(generated[k, k : k + valid_len], 0, eos_id - 1)

    t_dac = time.perf_counter()
    audio = bundle["sess_dac"].run(None, {"audio_codes": codes})[0].squeeze().astype(np.float32)
    logger.info(
        "Indic-Parler IOBind chunk: voice=%s chars=%d steps=%d (%.1f steps/s) ar=%.2fs dac=%.2fs dur=%.2fs",
        voice_id, len(chunk), cur_step, cur_step / max(ar_dt, 1e-6), ar_dt, time.perf_counter() - t_dac, len(audio) / _PARLER_SR,
    )
    return audio


def _synthesize_parler_chunk(
    bundle: dict,
    voice_id: str,
    speaker_desc: str,
    chunk: str,
    job_id: int | None = None,
) -> np.ndarray:
    """Synthesize one clean Urdu chunk (uses GPU IOBinding when CUDA is active)."""
    if bundle.get("use_cuda_iobind"):
        return _synthesize_parler_chunk_iobind(bundle, voice_id, speaker_desc, chunk, job_id=job_id)

    num_cb = bundle["num_codebooks"]
    eos_id = bundle["eos_id"]
    bos_id = bundle["bos_id"]

    enc_hidden, desc_mask = _get_speaker_hidden(bundle, voice_id, speaker_desc)
    prompt_ids = _encode_parler_text(bundle["tokenizer"], chunk)
    prompt_mask = np.ones_like(prompt_ids, dtype=np.int64)
    prompt_len = prompt_ids.shape[1]

    max_steps = min(650, max(200, int(len(chunk) * 6.8)))
    min_steps = min(80, max(35, len(chunk)))
    codec_bos = np.full((1, num_cb, 1), bos_id, dtype=np.int64)

    t0 = time.perf_counter()
    outs = bundle["sess_dec0"].run(None, {
        "codec_input_ids": codec_bos,
        "prompt_input_ids": prompt_ids,
        "prompt_attention_mask": prompt_mask,
        "encoder_hidden_states": enc_hidden,
        "encoder_attention_mask": desc_mask,
    })
    logits = outs[0]
    kv = {
        name.replace("present.", "past_key_values."): val
        for name, val in zip(bundle["dec0_out_names"][1:], outs[1:])
    }

    rng = np.random.default_rng(42)
    generated = np.full((num_cb, max_steps), eos_id, dtype=np.int64)
    eos_seen_at: list[int | None] = [None] * num_cb
    cur_step = 0
    past_len = prompt_len + 1

    for step in range(max_steps):
        if job_id is not None and _is_parler_cancelled(job_id):
            logger.info("Indic-Parler job %d cancelled at step %d/%d", job_id, step, max_steps)
            raise RuntimeError("TTS job cancelled")

        raw_next = _sample_codebooks(logits[:, -1, :], rng, eos_id, num_cb, allow_eos=(step >= min_steps), temp=0.7, top_k=30)
        next_tokens = np.zeros(num_cb, dtype=np.int64)
        for k in range(num_cb):
            if step < k:
                next_tokens[k] = bos_id
            elif eos_seen_at[k] is not None:
                next_tokens[k] = eos_id
            elif k > 0 and eos_seen_at[k - 1] is not None and (step - eos_seen_at[k - 1]) >= 1:
                next_tokens[k] = eos_id
                eos_seen_at[k] = step
            else:
                tok_k = int(raw_next[k])
                if tok_k == eos_id:
                    eos_seen_at[k] = step
                next_tokens[k] = tok_k

        generated[:, step] = next_tokens
        cur_step = step + 1
        if all(e is not None for e in eos_seen_at):
            break

        full_t = past_len + 1
        feed = {
            "codec_input_ids": next_tokens.reshape(1, num_cb, 1),
            "attention_mask": np.ones((1, full_t), dtype=np.int64),
            "encoder_attention_mask": desc_mask,
            "cache_position": np.array([past_len], dtype=np.int64),
        }
        feed.update(kv)
        outs = bundle["sess_dec"].run(None, feed)
        logits = outs[0]
        kv = {
            name.replace("present.", "past_key_values."): val
            for name, val in zip(bundle["dec_out_names"][1:], outs[1:])
        }
        past_len = full_t

    ar_dt = time.perf_counter() - t0
    valid_len = eos_seen_at[0] if eos_seen_at[0] is not None else max(0, cur_step - num_cb)
    valid_len = min(valid_len, max(0, cur_step - num_cb))
    if valid_len <= 0:
        raise ValueError("Indic-Parler-TTS generated no valid audio frames.")

    codes = np.zeros((1, num_cb, valid_len), dtype=np.int64)
    for k in range(num_cb):
        codes[0, k, :] = np.clip(generated[k, k : k + valid_len], 0, eos_id - 1)

    t_dac = time.perf_counter()
    audio = bundle["sess_dac"].run(None, {"audio_codes": codes})[0].squeeze().astype(np.float32)
    logger.info(
        "Indic-Parler chunk: voice=%s chars=%d steps=%d ar=%.2fs dac=%.2fs dur=%.2fs",
        voice_id, len(chunk), cur_step, ar_dt, time.perf_counter() - t_dac, len(audio) / _PARLER_SR,
    )
    return audio


def _synthesize_parler_wav(text: str, voice_id: str, speaker_desc: str, job_id: int | None = None) -> bytes:
    """Synthesize Urdu text offline via Indic-Parler-TTS into 44.1 kHz WAV bytes."""
    if job_id is None:
        job_id = _next_parler_job_id()
    with _parler_lock:
        if _is_parler_cancelled(job_id):
            raise RuntimeError("TTS job cancelled")
        # Release Ollama LLM from 6 GB VRAM before loading/running Parler GPU kernels
        _unload_ollama_vram()
        bundle = _load_parler()
        pause = np.zeros(int(_PARLER_SR * 0.16), dtype=np.float32)
        chunks = _chunk_text(text, max_chars=95)[:8]
        if not chunks:
            raise ValueError("Text contains no speakable content.")

        segments: list[np.ndarray] = []
        for chunk in chunks:
            audio = _synthesize_parler_chunk(bundle, voice_id, speaker_desc, chunk, job_id=job_id)
            if audio.size > 0:
                segments.append(audio)
                segments.append(pause)

    if not segments:
        raise ValueError("Indic-Parler-TTS produced empty audio.")

    combined = np.concatenate(segments)
    peak = float(np.max(np.abs(combined)))
    if peak > 0:
        combined = combined / max(peak, 1.0)
    pcm16 = np.clip(combined * 32767.0, -32768.0, 32767.0).astype(np.int16)

    buf = io.BytesIO()
    wavfile.write(buf, _PARLER_SR, pcm16)
    return buf.getvalue()


def _synthesize_wav_bytes(text: str, voice_id: str, speaking_rate: float, job_id: int | None = None) -> bytes:
    """Synthesize speech 100% offline and return 16-bit PCM WAV bytes."""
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

    return _synthesize_parler_wav(text, voice_id, voice_info["speaker_desc"], job_id=job_id)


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
    return bool(voice_id and voice_id in LOCAL_VOICES and LOCAL_VOICES[voice_id]["engine"] == "indic_parler")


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
    """Prepare sentence chunks once (including single local Roman Urdu transliteration)."""
    if not request.text or not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    text = request.text[:1500]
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
    max_chunk = 95 if engine == "indic_parler" else 220
    chunks = _chunk_text(text, max_chars=max_chunk)[:10]

    logger.info(
        "TTS prepare (offline): req_voice=%s -> voice=%s (engine=%s, lang=%s, chunks=%d, translit=%s)",
        request.voice, voice_id, engine, request.language, len(chunks), wanted_translit,
    )
    return {
        "chunks": chunks,
        "voice": voice_id,
        "language": "urdu_script" if has_urdu_script else (request.language or "english"),
    }


@router.post("/cancel")
async def cancel_tts(current_user=Depends(get_current_user)):
    """Immediately cancel any running Indic-Parler-TTS generation and free the GPU lock."""
    job_id = _next_parler_job_id()
    logger.info("TTS cancel requested by %s (new job_id=%d)", current_user.email, job_id)
    return {"cancelled": True, "job_id": job_id}


@router.post("/speak")
async def speak(
    request: TTSRequest,
    http_request: Request,
    current_user=Depends(get_current_user),
):
    """Convert text to speech 100% offline and return WAV audio."""
    if not request.text or not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    text = request.text[:1500]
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
        "Offline TTS request from %s: voice=%s (engine=%s), lang=%s, rate=%.2f, text_len=%d",
        current_user.email, voice_id, voice_info["engine"], request.language, speaking_rate, len(text),
    )

    job_id = _next_parler_job_id() if voice_info["engine"] == "indic_parler" else None
    synth_task = asyncio.create_task(asyncio.to_thread(_synthesize_wav_bytes, text, voice_id, speaking_rate, job_id))

    # Cancel background Parler thread immediately if the browser disconnects/clicks Stop
    async def _watch_disconnect():
        while not synth_task.done():
            if await http_request.is_disconnected():
                if job_id is not None:
                    _next_parler_job_id()
                    logger.info("Client disconnected; cancelling Indic-Parler job %d", job_id)
                break
            await asyncio.sleep(0.25)

    watcher = asyncio.create_task(_watch_disconnect()) if job_id is not None else None
    try:
        wav_bytes = await synth_task
    except FileNotFoundError as exc:
        logger.error("Offline TTS model missing: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc))
    except RuntimeError as exc:
        if "cancelled" in str(exc).lower():
            raise HTTPException(status_code=499, detail="TTS request cancelled")
        logger.error("Offline TTS generation failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Offline TTS generation failed: {exc}")
    except Exception as exc:
        logger.error("Offline TTS generation failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Offline TTS generation failed: {exc}")
    finally:
        if watcher is not None:
            watcher.cancel()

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
    """List locally available 100% offline TTS voices (zero network calls)."""
    voices = []
    for v in LOCAL_VOICES.values():
        if v["engine"] == "kokoro":
            available = (_KOKORO_DIR / "kokoro-v1.0.onnx").exists()
        else:
            available = (_PARLER_DIR / "decoder_with_past_model_q4f16.onnx").exists() and _PARLER_DAC_PATH.exists()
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
        "parler_device": (
            "cuda" if (_parler_bundle and _parler_bundle.get("use_cuda_iobind"))
            else ("cpu" if _parler_bundle else "unloaded")
        ),
    }
