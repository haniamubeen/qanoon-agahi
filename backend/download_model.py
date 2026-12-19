"""
download_model.py – Idempotent model downloader for Qanoon Agahi.

Checks which local models and Ollama models are already installed and ONLY
downloads the ones that are missing:
  1. Embedding model:  backend/models/minilm
  2. English TTS:      backend/models/tts/kokoro/{kokoro-v1.0.onnx, voices-v1.0.bin}
  3. Urdu Audio Codec: backend/models/tts/snac_24khz
  4. Ollama LLM:       gemma4:e4b (configurable via LLM_MODEL env var)
  5. Ollama Urdu TTS:  hf.co/mradermacher/Orpheus-Urdu-TTS-Zia-Mohyeddin-GGUF:Q4_K_M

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
SNAC_DIR = MODELS_DIR / "tts" / "snac_24khz"

EMBEDDING_REPO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
SNAC_REPO = "hubertsiuzdak/snac_24khz"
KOKORO_FILES = {
    "kokoro-v1.0.onnx": "https://huggingface.co/fastrtc/kokoro-onnx/resolve/main/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://huggingface.co/fastrtc/kokoro-onnx/resolve/main/voices-v1.0.bin",
}
DEFAULT_OLLAMA_MODELS = [
    os.getenv("LLM_MODEL", "gemma4:e4b"),
    "hf.co/mradermacher/Orpheus-Urdu-TTS-Zia-Mohyeddin-GGUF:Q4_K_M",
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


def ensure_snac() -> bool:
    """Download local SNAC 24 kHz audio codec decoder for Orpheus-Urdu if missing."""
    if (SNAC_DIR / "config.json").exists() and (SNAC_DIR / "pytorch_model.bin").exists():
        print(f"[SKIP] SNAC 24kHz decoder already exists: {SNAC_DIR}")
        return True

    print(f"[DOWNLOAD] {SNAC_REPO} -> {SNAC_DIR} ...")
    try:
        from huggingface_hub import snapshot_download

        SNAC_DIR.mkdir(parents=True, exist_ok=True)
        snapshot_download(SNAC_REPO, local_dir=str(SNAC_DIR))
        print(f"[OK] Saved SNAC 24kHz decoder to {SNAC_DIR}")
        return True
    except Exception as exc:
        print(f"[ERROR] Failed to download SNAC 24kHz decoder: {exc}")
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
        help="Skip pulling Ollama LLM/TTS models.",
    )
    args = parser.parse_args()

    print("=== Qanoon Agahi Model Check & Downloader ===")
    results = [
        ("MiniLM Embeddings", ensure_minilm()),
        ("Kokoro-82M English TTS", ensure_kokoro()),
        ("SNAC 24kHz Urdu Codec", ensure_snac()),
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
