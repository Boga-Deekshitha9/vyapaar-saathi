from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ai_config import ai_settings
from app.models.voice_conversation import VoiceConversation


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def get_or_create_conversation(
    db: Session,
    business_id: int,
    user_id: int,
    session_uuid: str | None = None,
    preferred_language: str = "en",
    for_update: bool = False,
) -> VoiceConversation:
    """Fetch an active conversation owned by (user_id, business_id) or create a new one."""
    now = _utcnow()
    if session_uuid:
        stmt = select(VoiceConversation).where(
            VoiceConversation.session_uuid == session_uuid,
            VoiceConversation.business_id == business_id,
            VoiceConversation.user_id == user_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        conv = db.execute(stmt).scalar_one_or_none()
        if conv is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found",
            )
        if _ensure_aware(conv.expires_at) < now:
            conv.status = "expired"
            conv.pending_state = None
            conv.pending_confirmation_id = None
            conv.pending_confirmation_expires_at = None
            db.add(conv)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Conversation session has expired. Please start a new conversation.",
            )
        return conv

    conv = VoiceConversation(
        session_uuid=uuid.uuid4().hex,
        business_id=business_id,
        user_id=user_id,
        preferred_language=preferred_language,
        status="active",
        messages=[],
        last_activity_at=now,
        expires_at=now + timedelta(minutes=ai_settings.conversation_ttl_minutes),
    )
    db.add(conv)
    db.flush()
    return conv


def append_message(
    conv: VoiceConversation,
    role: str,
    text: str,
    language: str,
) -> None:
    """Append a turn to the conversation history and extend session TTL."""
    now = _utcnow()
    history = list(conv.messages or [])
    history.append(
        {
            "role": role,
            "text": text,
            "language": language,
            "timestamp": now.isoformat(),
        }
    )
    conv.messages = history[-30:]
    conv.last_activity_at = now
    conv.expires_at = now + timedelta(minutes=ai_settings.conversation_ttl_minutes)


def list_user_conversations(
    db: Session,
    business_id: int,
    user_id: int,
    skip: int = 0,
    limit: int = 20,
) -> list[VoiceConversation]:
    """List conversations belonging strictly to (user_id, business_id)."""
    stmt = (
        select(VoiceConversation)
        .where(
            VoiceConversation.business_id == business_id,
            VoiceConversation.user_id == user_id,
        )
        .order_by(VoiceConversation.last_activity_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.execute(stmt).scalars().all())


def get_user_conversation(
    db: Session,
    business_id: int,
    user_id: int,
    session_uuid: str,
) -> VoiceConversation:
    """Fetch a single conversation scoped strictly to (user_id, business_id)."""
    stmt = select(VoiceConversation).where(
        VoiceConversation.session_uuid == session_uuid,
        VoiceConversation.business_id == business_id,
        VoiceConversation.user_id == user_id,
    )
    conv = db.execute(stmt).scalar_one_or_none()
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )
    return conv


def update_conversation_language(
    db: Session,
    business_id: int,
    user_id: int,
    session_uuid: str,
    preferred_language: str,
) -> VoiceConversation:
    """Update the preferred language for a user's conversation."""
    conv = get_user_conversation(db, business_id, user_id, session_uuid)
    conv.preferred_language = preferred_language
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv
