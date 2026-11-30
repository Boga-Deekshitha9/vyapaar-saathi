from __future__ import annotations

import json
from typing import Any

import httpx

from app.core.ai_config import AISettings
from app.providers.base import (
    AIProviderError,
    AIProviderTimeoutError,
    AIProviderUnavailableError,
    LLMProvider,
)
from app.schemas.voice import IntentExtractionResult

COMPACT_INTENT_SYSTEM_PROMPT = """Extract the intent and explicitly stated entities from the latest utterance. Use pending_state and recent_history only to resolve a follow-up or correction. Never invent facts or calculate a sale total.

Return only JSON with exactly these fields:
{"intent":"unknown","entities":{},"missing_fields":[],"requires_clarification":false,"clarification_question":null,"is_correction":false,"confidence":0.0}

Choose intent only from available_intents. Use numeric JSON values for quantity and money. For create_sale, use unit_selling_price only for the agreed per-item transaction price. Set amount_paid only to an amount explicitly paid; a sale price or total is not payment. Use is_full_payment=true only when explicitly stated. Keep product and customer names as spoken. If product identity, quantity, price, or payment facts are unclear, ask one concise clarification in the user's language. Never authorize a write; the application always requires explicit confirmation."""


class OllamaLLMProvider(LLMProvider):
    """Local intent and entity extraction using an Ollama-hosted model."""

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
        context_payload = {
            "language": language,
            "pending_state": pending_state,
            "recent_history": conversation_history[-2:] if pending_state else [],
            "available_intents": sorted(
                {tool["name"] for tool in available_tools if tool.get("name")}
            ),
            "utterance": transcript,
        }

        body = {
            "model": self.settings.llm_model,
            "stream": False,
            "format": "json",
            "keep_alive": "10m",
            "options": {
                "temperature": 0,
                "num_ctx": 2048,
                "num_predict": 256,
            },
            "messages": [
                {"role": "system", "content": COMPACT_INTENT_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        json.dumps(context_payload, ensure_ascii=False)
                        + "\n/no_think"
                    ),
                },
            ],
        }

        try:
            with httpx.Client(
                timeout=self.settings.request_timeout_seconds
            ) as client:
                response = client.post(
                    f"{self.settings.ollama_base_url}/api/chat",
                    json=body,
                )
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise AIProviderTimeoutError(
                "Ollama LLM request timed out"
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise AIProviderError(
                f"Ollama returned HTTP {exc.response.status_code}"
            ) from exc
        except httpx.HTTPError as exc:
            raise AIProviderUnavailableError(
                "Could not connect to the local Ollama server. "
                "Check that Ollama is running."
            ) from exc

        try:
            payload = response.json()
            content = payload["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("Empty response content")

            cleaned = content.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.removeprefix("```json").removeprefix("```")
                cleaned = cleaned.removesuffix("```").strip()

            parsed = json.loads(cleaned)
            return IntentExtractionResult.model_validate(parsed)
        except (KeyError, TypeError, ValueError) as exc:
            raise AIProviderError(
                "Ollama returned invalid structured intent output"
            ) from exc
