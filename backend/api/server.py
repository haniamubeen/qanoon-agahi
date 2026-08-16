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
from typing import Optional
from pathlib import Path

# Ensure backend root is importable
_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

# NOTE: 'whisper' is NOT imported here on purpose.
# It is lazy-imported inside the voice endpoint to avoid consuming RAM
# when only text queries are being used. This prevents Ollama from
# unloading Llama-3 due to memory pressure.
from fastapi import FastAPI, HTTPException, UploadFile, File, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from pipeline import run_rag_pipeline
from database import init_db, ChatSession, ChatMessage, get_db
from api.auth import router as auth_router
from api.admin import router as admin_router
from api.chat import router as chat_router
from api.tts import router as tts_router
from api.middleware import get_current_user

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


# ── Lifespan (DB init on startup) ───────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database tables on startup."""
    logger.info("⚖️  Initializing Qanoon Agahi database...")
    await init_db()
    logger.info("✅ Database initialized successfully.")
    yield


# ── FastAPI App ──────────────────────────────────────────────────────────────
app = FastAPI(
    title="Qanoon Agahi API",
    description="Local, privacy-first legal rights awareness API for Pakistani citizens.",
    version="2.0.0",
    lifespan=lifespan,
)

# ── Mount Routers ────────────────────────────────────────────────────────────
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(chat_router)
app.include_router(tts_router)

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
    session_id: Optional[str] = Field(None, description="Chat session ID for context-aware follow-ups")


class LegalResponseModel(BaseModel):
    """Structured legal response returned to the frontend."""
    summary: str = ""
    docs: list[str] = []
    lawyer: str = ""
    court: str = ""
    steps: list[str] = []
    language: str = "english"


class QueryResponse(BaseModel):
    """Full API response wrapper."""
    success: bool = True
    data: LegalResponseModel
    query: str


# ── Endpoints ────────────────────────────────────────────────────────────────
@app.get("/health")
async def health_check():
    """Simple health check to verify the server is running."""
    return {"status": "ok", "service": "Qanoon Agahi API", "version": "2.0.0"}


@app.post("/api/query/text", response_model=QueryResponse)
async def query_text(
    request: QueryRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Process a legal text query through the RAG pipeline.

    Receives a user question, retrieves relevant legal documents,
    sends them to the local LLM, and returns a structured response.
    If session_id is provided, loads recent conversation history for context.
    Requires authentication.
    """
    logger.info("Received query from user %s: %s", current_user.email, request.query)

    try:
        # Load conversation history if session_id is provided
        conversation_history = await _load_session_history(db, request.session_id, current_user.id)

        result = run_rag_pipeline(request.query, conversation_history=conversation_history)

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
async def query_voice(file: UploadFile = File(...), current_user=Depends(get_current_user)):
    """Process a voice query through Whisper and the RAG pipeline.
    Requires authentication.
    """
    logger.info("Received voice query from user %s: %s", current_user.email, file.filename)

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


# ── Helper: Load Session History ─────────────────────────────────────────────
async def _load_session_history(
    db: AsyncSession,
    session_id: str | None,
    user_id: str,
) -> list[dict[str, str]] | None:
    """Load recent messages from a chat session for context-aware responses.

    Returns None if session_id is not provided or session not found.
    Returns the last 6 messages (3 turns) as a list of {role, content} dicts.
    """
    if not session_id:
        return None

    # Verify session belongs to user
    session = await db.scalar(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == user_id,
        )
    )
    if not session:
        return None

    # Load recent messages (last 6 = 3 user-assistant turns)
    result = await db.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at)
    )
    messages = result.all()

    if not messages:
        return None

    # Convert to simple dicts; for assistant messages use the summary from structured_data
    history = []
    for m in messages[-6:]:
        content = m.content
        if m.role == "assistant" and m.structured_data:
            content = m.structured_data.get("summary", m.content)
        history.append({"role": m.role, "content": content})

    logger.info("Loaded %d messages from session %s for context.", len(history), session_id[:8])
    return history


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.server:app", host="0.0.0.0", port=8000, reload=True)
