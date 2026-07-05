"""
server.py – FastAPI backend for the Qanoon Agahi Legal RAG Platform.

Run with:  uvicorn api.server:app --reload --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import sys
import logging
import os
import shutil
import tempfile
from pathlib import Path

# Ensure backend root is importable
_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

# NOTE: 'whisper' is NOT imported here on purpose.
# It is lazy-imported inside the voice endpoint to avoid consuming RAM
# when only text queries are being used. This prevents Ollama from
# unloading Llama-3 due to memory pressure.
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from pipeline import run_rag_pipeline

# ── Logging ──────────────────────────────────────────────────────────────────
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="\033[92m%(asctime)s\033[0m │ %(levelname)-8s │ %(message)s",
    datefmt="%H:%M:%S",
)

# ── Whisper ──────────────────────────────────────────────────────────────────
# NOTE: We do NOT preload Whisper at startup to avoid RAM conflicts with Llama-3.
# Whisper is loaded on-demand for voice queries and unloaded after transcription.
WHISPER_MODEL_SIZE = "base"

# ── FastAPI App ──────────────────────────────────────────────────────────────
app = FastAPI(
    title="Qanoon Agahi API",
    description="Local, privacy-first legal rights awareness API for Pakistani citizens.",
    version="1.0.0",
)

# ── CORS ─────────────────────────────────────────────────────────────────────
# Allow the React/Vite frontend running on common dev ports
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",    # Vite default
        "http://localhost:3000",    # CRA / Next.js default
        "http://localhost:4173",    # Vite preview
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request / Response Models ────────────────────────────────────────────────
class QueryRequest(BaseModel):
    """Payload sent by the frontend."""
    query: str = Field(..., min_length=1, max_length=500, description="Legal question in English or Urdu")


class LegalResponseModel(BaseModel):
    """Structured legal response returned to the frontend."""
    summary: str = ""
    docs: list[str] = []
    lawyer: str = ""
    court: str = ""
    steps: list[str] = []


class QueryResponse(BaseModel):
    """Full API response wrapper."""
    success: bool = True
    data: LegalResponseModel
    query: str


# ── Endpoints ────────────────────────────────────────────────────────────────
@app.get("/health")
async def health_check():
    """Simple health check to verify the server is running."""
    return {"status": "ok", "service": "Qanoon Agahi API", "version": "1.0.0"}


@app.post("/api/query/text", response_model=QueryResponse)
async def query_text(request: QueryRequest):
    """Process a legal text query through the RAG pipeline.

    Receives a user question, retrieves relevant legal documents,
    sends them to the local LLM, and returns a structured response.
    """
    logger.info("Received query: %s", request.query)

    try:
        result = run_rag_pipeline(request.query)

        return QueryResponse(
            success=True,
            data=LegalResponseModel(**result),
            query=request.query,
        )
    except Exception as exc:
        logger.error("Pipeline error: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred processing your query: {str(exc)}",
        )


@app.post("/api/query/voice", response_model=QueryResponse)
async def query_voice(file: UploadFile = File(...)):
    """Process a voice query through Whisper and the RAG pipeline."""
    logger.info("Received voice query: %s", file.filename)

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as temp_file:
            shutil.copyfileobj(file.file, temp_file)
            temp_file_path = temp_file.name
    except Exception as exc:
        logger.error("Error saving voice file: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to save uploaded audio file.")

    try:
        # ── Step 1: Lazy-load Whisper, transcribe, then AGGRESSIVELY free RAM ──
        import whisper
        import gc

        logger.info("Loading Whisper '%s' model for transcription...", WHISPER_MODEL_SIZE)
        whisper_model = whisper.load_model(WHISPER_MODEL_SIZE)

        logger.info("Transcribing audio file: %s", temp_file_path)
        result = whisper_model.transcribe(temp_file_path)
        transcribed_text = result["text"].strip()
        logger.info("Transcribed text: %s", transcribed_text)

        # Aggressively free Whisper + PyTorch memory before Llama-3 runs
        del whisper_model
        del result
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
        logger.info("Whisper model unloaded. RAM freed for Llama-3.")

        # ── Step 2: Run RAG pipeline (Llama-3) with full RAM ─────────────
        rag_result = run_rag_pipeline(transcribed_text)

        return QueryResponse(
            success=True,
            data=LegalResponseModel(**rag_result),
            query=transcribed_text,
        )
    except Exception as exc:
        logger.error("Pipeline error on voice: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred processing your voice query: {str(exc)}",
        )
    finally:
        if os.path.exists(temp_file_path):
            os.unlink(temp_file_path)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.server:app", host="0.0.0.0", port=8000, reload=True)
