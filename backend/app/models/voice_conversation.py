from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, ForeignKey, Index, Integer, JSON, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base

if TYPE_CHECKING:
    from app.models.business import Business
    from app.models.user import User
    from app.models.voice_request import VoiceRequest


class VoiceConversation(Base):
    """Persistent multi-turn conversation session for voice and text assistant."""

    __tablename__ = "voice_conversations"
    __table_args__ = (
        Index(
            "ix_voice_conversations_business_user",
            "business_id",
            "user_id",
        ),
        Index(
            "ix_voice_conversations_expires_at",
            "expires_at",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_uuid: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    business_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("businesses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    preferred_language: Mapped[str] = mapped_column(
        String(10), default="en", server_default=text("'en'"), nullable=False
    )
    detected_language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), default="active", server_default=text("'active'"), nullable=False
    )
    current_intent: Mapped[str | None] = mapped_column(String(100), nullable=True)
    pending_state: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True
    )
    pending_confirmation_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    pending_confirmation_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    messages: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    last_idempotency_key: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    last_idempotency_response: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True
    )
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    business: Mapped[Business] = relationship("Business")
    user: Mapped[User] = relationship("User")
    requests: Mapped[list[VoiceRequest]] = relationship(
        "VoiceRequest", back_populates="conversation"
    )
