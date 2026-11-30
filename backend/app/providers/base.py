from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.schemas.voice import ASRResult, IntentExtractionResult, TTSResult


class AIProviderError(Exception):
    """Base error for AI/voice provider failures."""


class AIProviderUnavailableError(AIProviderError):
    """Raised when a configured provider has missing credentials or is down."""


class AIProviderTimeoutError(AIProviderError):
    """Raised when a provider request times out."""


class InvalidAudioError(AIProviderError):
    """Raised when uploaded audio is empty, corrupted, or unsupported."""


class ASRProvider(ABC):
    """Abstract Speech-to-Text provider."""

    @abstractmethod
    def transcribe(
        self,
        audio_bytes: bytes,
        filename: str,
        content_type: str | None = None,
        language_hint: str | None = None,
    ) -> ASRResult:
        """Transcribe audio bytes into text and detected language."""


class LLMProvider(ABC):
    """Abstract LLM intent & entity extraction provider."""

    @abstractmethod
    def extract_intent(
        self,
        transcript: str,
        language: str,
        conversation_history: list[dict[str, Any]],
        pending_state: dict[str, Any] | None,
        available_tools: list[dict[str, str]],
    ) -> IntentExtractionResult:
        """Extract structured intent and entities from a user utterance."""


class TTSProvider(ABC):
    """Abstract Text-to-Speech provider."""

    @abstractmethod
    def synthesize(self, text: str, language: str) -> TTSResult | None:
        """Synthesize text into audio, returning None if TTS is disabled."""
