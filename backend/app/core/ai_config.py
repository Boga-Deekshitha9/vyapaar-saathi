
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../../")
)
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))


@dataclass(frozen=True)
class AISettings:
    """Configuration for ASR, LLM, TTS providers and conversation management."""

    asr_provider: str
    asr_model: str
    llm_provider: str
    llm_model: str
    tts_provider: str
    tts_model: str
    tts_voice: str
    api_key: str
    base_url: str
    request_timeout_seconds: int
    max_audio_size_bytes: int
    supported_languages: tuple[str, ...]
    conversation_ttl_minutes: int
    confirmation_ttl_minutes: int

    # Local AI configuration
    ollama_base_url: str = "http://localhost:11434"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_cpu_threads: int = 4


@lru_cache(maxsize=1)
def get_ai_settings() -> AISettings:
    """Load AI provider configuration from environment variables."""

    langs_raw = os.getenv("SUPPORTED_LANGUAGES", "en,hi,te")

    langs = tuple(
        item.strip().lower()
        for item in langs_raw.split(",")
        if item.strip()
    ) or ("en", "hi", "te")

    return AISettings(
        asr_provider=os.getenv("ASR_PROVIDER", "mock").strip().lower(),
        asr_model=os.getenv("ASR_MODEL", "whisper-1").strip(),
        llm_provider=os.getenv("LLM_PROVIDER", "rule_based").strip().lower(),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini").strip(),
        tts_provider=os.getenv("TTS_PROVIDER", "none").strip().lower(),
        tts_model=os.getenv("TTS_MODEL", "tts-1").strip(),
        tts_voice=os.getenv("TTS_VOICE", "alloy").strip(),
        api_key=os.getenv(
            "AI_API_KEY",
            os.getenv("OPENAI_API_KEY", "")
        ).strip(),
        base_url=os.getenv(
            "AI_BASE_URL",
            "https://api.openai.com/v1"
        ).strip().rstrip("/"),
        request_timeout_seconds=max(
            5, int(os.getenv("AI_REQUEST_TIMEOUT_SECONDS", "30"))
        ),
        max_audio_size_bytes=max(
            1024,
            int(os.getenv("MAX_AUDIO_SIZE_BYTES", str(10 * 1024 * 1024)))
        ),
        supported_languages=langs,
        conversation_ttl_minutes=max(
            5, int(os.getenv("CONVERSATION_TTL_MINUTES", "60"))
        ),
        confirmation_ttl_minutes=max(
            1, int(os.getenv("CONFIRMATION_TTL_MINUTES", "10"))
        ),

        # Local AI settings
        ollama_base_url=os.getenv(
            "OLLAMA_BASE_URL",
            "http://localhost:11434"
        ).strip().rstrip("/"),
        whisper_device=os.getenv("WHISPER_DEVICE", "cpu").strip(),
        whisper_compute_type=os.getenv(
            "WHISPER_COMPUTE_TYPE", "int8"
        ).strip(),
        whisper_cpu_threads=max(
            1, int(os.getenv("WHISPER_CPU_THREADS", "4"))
        ),
    )


ai_settings = get_ai_settings()
