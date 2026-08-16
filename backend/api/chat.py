"""
chat.py – Chat History API routes for Qanoon Agahi.

Provides endpoints for creating, listing, loading, renaming, and deleting
chat sessions and their messages. All endpoints are user-scoped — users
can only access their own conversations.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from database import ChatSession, ChatMessage, User, get_db
from api.middleware import get_current_user

# ── Logging ──────────────────────────────────────────────────────────────────
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["Chat History"])


# ── Pydantic Models ──────────────────────────────────────────────────────────

class CreateSessionRequest(BaseModel):
    title: str


class RenameSessionRequest(BaseModel):
    title: str


class SaveMessageRequest(BaseModel):
    role: str  # 'user' or 'assistant'
    content: str
    structured_data: Optional[dict] = None


class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    structured_data: Optional[dict] = None
    created_at: datetime


class SessionResponse(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int


class SessionDetailResponse(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[MessageResponse]


# ── Routes ───────────────────────────────────────────────────────────────────

@router.post("/sessions", status_code=status.HTTP_201_CREATED)
async def create_session(
    request: CreateSessionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new chat session for the authenticated user."""
    session = ChatSession(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        title=request.title.strip() or "New Chat",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    logger.info("Chat session created: %s for user %s", session.id, current_user.email)
    return {
        "id": session.id,
        "title": session.title,
        "created_at": session.created_at,
        "updated_at": session.updated_at,
    }


@router.get("/sessions", response_model=list[SessionResponse])
async def list_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all chat sessions for the authenticated user, newest first."""
    # Subquery to count messages per session
    msg_count_sub = (
        select(
            ChatMessage.session_id,
            func.count(ChatMessage.id).label("msg_count"),
        )
        .group_by(ChatMessage.session_id)
        .subquery()
    )

    result = await db.execute(
        select(
            ChatSession,
            func.coalesce(msg_count_sub.c.msg_count, 0).label("message_count"),
        )
        .outerjoin(msg_count_sub, ChatSession.id == msg_count_sub.c.session_id)
        .where(ChatSession.user_id == current_user.id)
        .order_by(desc(ChatSession.updated_at))
    )

    sessions = []
    for row in result.all():
        s = row[0]
        sessions.append(SessionResponse(
            id=s.id,
            title=s.title,
            created_at=s.created_at,
            updated_at=s.updated_at,
            message_count=row[1],
        ))
    return sessions


@router.get("/sessions/{session_id}", response_model=SessionDetailResponse)
async def get_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a specific chat session with all its messages."""
    session = await db.scalar(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id,
        )
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    messages_result = await db.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at)
    )
    messages = messages_result.all()

    return SessionDetailResponse(
        id=session.id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=[
            MessageResponse(
                id=m.id,
                role=m.role,
                content=m.content,
                structured_data=m.structured_data,
                created_at=m.created_at,
            )
            for m in messages
        ],
    )


@router.post("/sessions/{session_id}/messages", status_code=status.HTTP_201_CREATED)
async def add_message(
    session_id: str,
    request: SaveMessageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add a message to a chat session."""
    # Verify session belongs to user
    session = await db.scalar(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id,
        )
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if request.role not in ("user", "assistant"):
        raise HTTPException(status_code=400, detail="Role must be 'user' or 'assistant'")

    message = ChatMessage(
        id=str(uuid.uuid4()),
        session_id=session_id,
        role=request.role,
        content=request.content,
        structured_data=request.structured_data,
        created_at=datetime.now(timezone.utc),
    )
    db.add(message)

    # Update session timestamp
    session.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(message)

    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "structured_data": message.structured_data,
        "created_at": message.created_at,
    }


@router.put("/sessions/{session_id}")
async def rename_session(
    session_id: str,
    request: RenameSessionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Rename a chat session."""
    session = await db.scalar(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id,
        )
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    session.title = request.title.strip() or session.title
    session.updated_at = datetime.now(timezone.utc)
    await db.commit()

    return {"id": session.id, "title": session.title}


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a chat session and all its messages."""
    session = await db.scalar(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id,
        )
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    await db.delete(session)  # cascade deletes messages
    await db.commit()

    logger.info("Chat session deleted: %s by user %s", session_id, current_user.email)
    return {"success": True, "message": "Session deleted"}
