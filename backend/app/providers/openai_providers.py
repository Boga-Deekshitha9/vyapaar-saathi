from __future__ import annotations

import base64
import json
from typing import Any

import httpx

from app.core.ai_config import AISettings
from app.prompts.intent_prompt import INTENT_SYSTEM_PROMPT
from app.providers.base import (
    AIProviderError,
    AIProviderTimeoutError,
    AIProviderUnavailableError,
    ASRProvider,
    InvalidAudioError,
    LLMProvider,
    TTSProvider,
)
from app.schemas.voice import ASRResult, IntentExtractionResult, TTSResult

SUPPORTED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".webm", ".ogg", ".flac", ".mp4"}
WHISPER_LANG_MAP = {
    "english": "en",
    "en": "en",
    "hindi": "hi",
    "hi": "hi",
    "telugu": "te",
    "te": "te",
}


class OpenAIASRProvider(ASRProvider):
    """OpenAI Whisper / compatible Speech-to-Text provider."""

    def __init__(self, settings: AISettings) -> None:
        self.settings = settings

    def transcribe(
        self,
        audio_bytes: bytes,
        filename: str,
        content_type: str | None = None,
        language_hint: str | None = None,
    ) -> ASRResult:
        if not audio_bytes:
            raise InvalidAudioError("Uploaded audio file is empty")
        if len(audio_bytes) > self.settings.max_audio_size_bytes:
            raise InvalidAudioError(
                f"Audio file exceeds maximum size of {self.settings.max_audio_size_bytes} bytes"
            )
        ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext and ext not in SUPPORTED_AUDIO_EXTENSIONS:
            raise InvalidAudioError(
                f"Unsupported audio format '{ext}'. Supported: {sorted(SUPPORTED_AUDIO_EXTENSIONS)}"
            )
        if not self.settings.api_key:
            raise AIProviderUnavailableError(
                "AI_API_KEY is not configured for ASR provider"
            )

        data: dict[str, str] = {
            "model": self.settings.asr_model,
            "response_format": "verbose_json",
        }
        if language_hint in self.settings.supported_languages:
            data["language"] = language_hint

        headers = {"Authorization": f"Bearer {self.settings.api_key}"}
        files = {
            "file": (
                filename or "audio.wav",
                audio_bytes,
                content_type or "audio/wav",
            )
        }

        try:
            with httpx.Client(
                timeout=self.settings.request_timeout_seconds
            ) as client:
                resp = client.post(
                    f"{self.settings.base_url}/audio/transcriptions",
                    headers=headers,
                    data=data,
                    files=files,
                )
        except httpx.TimeoutException as exc:
            raise AIProviderTimeoutError("ASR provider request timed out") from exc
        except httpx.HTTPError as exc:
            raise AIProviderUnavailableError("ASR provider connection failed") from exc

        if resp.status_code >= 400:
            raise AIProviderError(
                f"ASR provider returned HTTP {resp.status_code}"
            )

        payload = resp.json()
        text = str(payload.get("text", "")).strip()
        if not text:
            raise InvalidAudioError("Could not transcribe speech from audio")

        raw_lang = str(payload.get("language", language_hint or "en")).lower()
        detected = WHISPER_LANG_MAP.get(raw_lang, "en")
        return ASRResult(
            text=text,
            detected_language=detected,
            duration_seconds=payload.get("duration"),
            metadata={"provider": "openai", "model": self.settings.asr_model},
        )


class OpenAILLMProvider(LLMProvider):
    """OpenAI / compatible Chat Completions JSON-mode intent extractor."""

    def __init__(self, settings: AISettings) -> None:
        self.settings = settings

    def extract_intent(
        self,
        transcript: str,
        language: str,
        conversation_history: list[dict[str, Any]],
        pending_state: dict[str, Any] | None,
        available_tools: list[dict[str, str]],
    ) -> IntentExtractionResult:
        if not self.settings.api_key:
            raise AIProviderUnavailableError(
                "AI_API_KEY is not configured for LLM provider"
            )

        context_payload = {
            "language": language,
            "pending_state": pending_state,
            "recent_history": conversation_history[-6:],
            "available_tools": available_tools,
            "user_utterance": transcript,
        }
        headers = {
            "Authorization": f"Bearer {self.settings.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.settings.llm_model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": INTENT_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(context_payload)},
            ],
        }

        try:
            with httpx.Client(
                timeout=self.settings.request_timeout_seconds
            ) as client:
                resp = client.post(
                    f"{self.settings.base_url}/chat/completions",
                    headers=headers,
                    json=body,
                )
        except httpx.TimeoutException as exc:
            raise AIProviderTimeoutError("LLM provider request timed out") from exc
        except httpx.HTTPError as exc:
            raise AIProviderUnavailableError("LLM provider connection failed") from exc

        if resp.status_code >= 400:
            raise AIProviderError(
                f"LLM provider returned HTTP {resp.status_code}"
            )

        try:
            content = resp.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            return IntentExtractionResult.model_validate(parsed)
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise AIProviderError(
                "LLM provider returned invalid structured intent output"
            ) from exc


class OpenAITTSProvider(TTSProvider):
    """OpenAI / compatible Text-to-Speech provider."""

    def __init__(self, settings: AISettings) -> None:
        self.settings = settings

    def synthesize(self, text: str, language: str) -> TTSResult | None:
        if not self.settings.api_key:
            raise AIProviderUnavailableError(
                "AI_API_KEY is not configured for TTS provider"
            )

        headers = {
            "Authorization": f"Bearer {self.settings.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.settings.tts_model,
            "voice": self.settings.tts_voice,
            "input": text,
            "response_format": "mp3",
        }
        try:
            with httpx.Client(
                timeout=self.settings.request_timeout_seconds
            ) as client:
                resp = client.post(
                    f"{self.settings.base_url}/audio/speech",
                    headers=headers,
                    json=body,
                )
        except httpx.TimeoutException as exc:
            raise AIProviderTimeoutError("TTS provider request timed out") from exc
        except httpx.HTTPError as exc:
            raise AIProviderUnavailableError("TTS provider connection failed") from exc

        if resp.status_code >= 400:
            raise AIProviderError(
                f"TTS provider returned HTTP {resp.status_code}"
            )

        encoded = base64.b64encode(resp.content).decode("ascii")
        return TTSResult(
            audio_base64=encoded,
            content_type="audio/mpeg",
            provider="openai",
        )
