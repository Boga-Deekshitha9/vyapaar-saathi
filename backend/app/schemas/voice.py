from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class IntentExtractionResult(BaseModel):
    """Validated structured output from the LLM intent parser."""

    intent: str = Field(..., min_length=1, max_length=100)
    entities: dict[str, Any] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    requires_clarification: bool = False
    clarification_question: str | None = None
    is_correction: bool = False
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class VoiceChatRequest(BaseModel):
    """Text-based assistant request for testing and chat fallback."""

    model_config = ConfigDict(extra="forbid")

    business_id: int
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, max_length=64)
    language: str | None = Field(default=None, pattern="^(en|hi|te)$")
    idempotency_key: str | None = Field(default=None, max_length=128)


class VoiceConfirmRequest(BaseModel):
    """Explicit confirmation or rejection for a pending write operation."""

    model_config = ConfigDict(extra="forbid")

    business_id: int
    conversation_id: str = Field(..., min_length=1, max_length=64)
    confirmation_id: str = Field(..., min_length=1, max_length=64)
    confirmed: bool
    idempotency_key: str | None = Field(default=None, max_length=128)


class LanguagePreferenceUpdate(BaseModel):
    """Update preferred language for a conversation or user assistant session."""

    model_config = ConfigDict(extra="forbid")

    preferred_language: str = Field(..., pattern="^(en|hi|te)$")


class VoiceAssistantResponse(BaseModel):
    """Unified response returned by /voice/process, /voice/chat, and /voice/confirm."""

    conversation_id: str
    transcribed_text: str
    detected_language: str
    response_language: str
    recognized_intent: str | None
    assistant_response: str
    requires_clarification: bool = False
    confirmation_pending: bool = False
    confirmation_id: str | None = None
    pending_action_summary: dict[str, Any] | None = None
    action_executed: bool = False
    action_result: dict[str, Any] | None = None
    audio_base64: str | None = None
    audio_content_type: str | None = None
    tts_error: str | None = None
    stage_timings_ms: dict[str, float] = Field(default_factory=dict)


class ConversationMessageItem(BaseModel):
    role: str
    text: str
    language: str
    timestamp: str


class VoiceConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_uuid: str
    business_id: int
    preferred_language: str
    detected_language: str | None
    status: str
    current_intent: str | None
    last_activity_at: datetime
    expires_at: datetime
    created_at: datetime


class VoiceConversationDetail(VoiceConversationSummary):
    pending_state: dict[str, Any] | None
    pending_confirmation_id: str | None
    pending_confirmation_expires_at: datetime | None
    messages: list[ConversationMessageItem] = []


class ASRResult(BaseModel):
    text: str
    detected_language: str
    duration_seconds: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    stage_timings_ms: dict[str, float] = Field(default_factory=dict)


class TTSResult(BaseModel):
    audio_base64: str
    content_type: str
    provider: str
