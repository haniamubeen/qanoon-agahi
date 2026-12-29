"""
download_model.py – Idempotent model downloader for Qanoon Agahi.

Checks which local models and Ollama models are already installed and ONLY
downloads the ones that are missing (100% offline runtime once downloaded):
  1. Embedding model:   backend/models/minilm
  2. English TTS:       backend/models/tts/kokoro/{kokoro-v1.0.onnx, voices-v1.0.bin}
  3. Urdu TTS (ONNX):   backend/models/tts/indic_parler (Indic-Parler-TTS q4f16 + DAC 44.1 kHz)
  4. Ollama LLM:        gemma4:e4b (configurable via LLM_MODEL env var)

Usage:
    python download_model.py
    python download_model.py --skip-ollama
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import urllib.request
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
MODELS_DIR = BACKEND_DIR / "models"
MINILM_DIR = MODELS_DIR / "minilm"
KOKORO_DIR = MODELS_DIR / "tts" / "kokoro"
PARLER_DIR = MODELS_DIR / "tts" / "indic_parler"

EMBEDDING_REPO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
KOKORO_FILES = {
    "kokoro-v1.0.onnx": "https://huggingface.co/fastrtc/kokoro-onnx/resolve/main/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://huggingface.co/fastrtc/kokoro-onnx/resolve/main/voices-v1.0.bin",
}
PARLER_REPO = "naklitechie/indic-parler-tts-ONNX"
PARLER_FILES = [
    "config.json",
    "generation_config.json",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer.model",
    "tokenizer_config.json",
    "text_encoder_q4f16.onnx",
    "text_encoder_q4f16.onnx.data",
    "decoder_model_q4f16.onnx",
    "decoder_model_q4f16.onnx.data",
    "decoder_with_past_model_q4f16.onnx",
    "decoder_with_past_model_q4f16.onnx.data",
]
DAC_REPO = "onnx-community/dac_44khz-ONNX"
DAC_FILE = "onnx/decoder_model_fp16.onnx"

DEFAULT_OLLAMA_MODELS = [
    os.getenv("LLM_MODEL", "gemma4:e4b"),
]


def ensure_minilm() -> bool:
    """Download the local multilingual MiniLM embedding model if missing."""
    if (MINILM_DIR / "config.json").exists():
        print(f"[SKIP] MiniLM embedding model already exists: {MINILM_DIR}")
        return True

    print(f"[DOWNLOAD] {EMBEDDING_REPO} -> {MINILM_DIR} ...")
    try:
        from sentence_transformers import SentenceTransformer

        MINILM_DIR.mkdir(parents=True, exist_ok=True)
        model = SentenceTransformer(EMBEDDING_REPO)
        model.save(str(MINILM_DIR))
        print(f"[OK] Saved MiniLM embedding model to {MINILM_DIR}")
        return True
    except Exception as exc:
        print(f"[ERROR] Failed to download MiniLM: {exc}")
        return False


def ensure_kokoro() -> bool:
    """Download Kokoro-82M ONNX English TTS model files if missing."""
    KOKORO_DIR.mkdir(parents=True, exist_ok=True)
    ok = True
    for filename, url in KOKORO_FILES.items():
        target = KOKORO_DIR / filename
        if target.exists() and target.stat().st_size > 1_000_000:
            print(f"[SKIP] Kokoro file already exists: {target}")
            continue
        print(f"[DOWNLOAD] {filename} -> {target} ...")
        try:
            tmp = target.with_suffix(target.suffix + ".part")
            urllib.request.urlretrieve(url, tmp)
            tmp.replace(target)
            size_mb = target.stat().st_size / 1e6
            print(f"[OK] Downloaded {filename} ({size_mb:.1f} MB)")
        except Exception as exc:
            print(f"[ERROR] Failed to download {filename}: {exc}")
            ok = False
    return ok


def ensure_indic_parler() -> bool:
    """Download Indic-Parler-TTS q4f16 ONNX + DAC 44.1 kHz vocoder if missing."""
    dac_target = PARLER_DIR / "dac" / DAC_FILE
    if all((PARLER_DIR / fn).exists() for fn in PARLER_FILES) and dac_target.exists():
        print(f"[SKIP] Indic-Parler-TTS ONNX bundle already exists: {PARLER_DIR}")
        return True

    try:
        from huggingface_hub import hf_hub_download

        PARLER_DIR.mkdir(parents=True, exist_ok=True)
        for fn in PARLER_FILES:
            if (PARLER_DIR / fn).exists():
                print(f"[SKIP] {fn} already exists")
                continue
            print(f"[DOWNLOAD] {PARLER_REPO}/{fn} ...", flush=True)
            hf_hub_download(repo_id=PARLER_REPO, filename=fn, local_dir=str(PARLER_DIR))

        if not dac_target.exists():
            dac_dir = PARLER_DIR / "dac"
            dac_dir.mkdir(parents=True, exist_ok=True)
            print(f"[DOWNLOAD] {DAC_REPO}/{DAC_FILE} ...", flush=True)
            hf_hub_download(repo_id=DAC_REPO, filename=DAC_FILE, local_dir=str(dac_dir))

        print(f"[OK] Indic-Parler-TTS ONNX bundle ready in {PARLER_DIR}")
        return True
    except Exception as exc:
        print(f"[ERROR] Failed to download Indic-Parler-TTS ONNX: {exc}")
        return False


def _get_installed_ollama_models() -> set[str] | None:
    """Return installed Ollama model tags (normalized), or None if query failed."""
    if not shutil.which("ollama"):
        return None
    try:
        proc = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode != 0:
            return None
        installed: set[str] = set()
        for line in proc.stdout.splitlines()[1:]:
            parts = line.split()
            if parts:
                name = parts[0].strip()
                installed.add(name)
                if name.endswith(":latest"):
                    installed.add(name[:-7])
        return installed
    except Exception:
        return None


def ensure_ollama_models(models: list[str]) -> bool:
    """Pull missing Ollama models automatically if Ollama CLI is installed."""
    if not shutil.which("ollama"):
        print("[WARNING] Ollama CLI not found in PATH.")
        print("          Install Ollama from https://ollama.com/download/windows then run:")
        for m in models:
            print(f"            ollama pull {m}")
        return False

    installed = _get_installed_ollama_models()
    if installed is None:
        print("[WARNING] Could not query 'ollama list'. Make sure Ollama is running, then run:")
        for m in models:
            print(f"            ollama pull {m}")
        return False

    ok = True
    for model_tag in models:
        short = model_tag[:-7] if model_tag.endswith(":latest") else model_tag
        if model_tag in installed or short in installed:
            print(f"[SKIP] Ollama model already installed: {model_tag}")
            continue
        print(f"[PULL] Pulling Ollama model '{model_tag}' (this may take a few minutes)...")
        try:
            proc = subprocess.run(["ollama", "pull", model_tag], check=False)
            if proc.returncode == 0:
                print(f"[OK] Pulled Ollama model: {model_tag}")
            else:
                print(f"[ERROR] Failed to pull Ollama model: {model_tag} (exit {proc.returncode})")
                ok = False
        except Exception as exc:
            print(f"[ERROR] Error pulling '{model_tag}': {exc}")
            ok = False
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description="Download missing Qanoon Agahi models.")
    parser.add_argument(
        "--skip-ollama",
        action="store_true",
        help="Skip pulling Ollama LLM models.",
    )
    args = parser.parse_args()

    print("=== Qanoon Agahi Model Check & Downloader ===")
    results = [
        ("MiniLM Embeddings", ensure_minilm()),
        ("Kokoro-82M English TTS", ensure_kokoro()),
        ("Indic-Parler-TTS Urdu ONNX", ensure_indic_parler()),
    ]
    if not args.skip_ollama:
        results.append(("Ollama Models", ensure_ollama_models(DEFAULT_OLLAMA_MODELS)))

    print("\n=== Summary ===")
    all_ok = True
    for label, ok in results:
        status = "OK" if ok else "INCOMPLETE"
        print(f"  - {label}: {status}")
        if not ok:
            all_ok = False

    if not all_ok:
        print("\n[NOTE] Re-run 'python download_model.py' after resolving any warnings above.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
