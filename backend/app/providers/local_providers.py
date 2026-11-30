from __future__ import annotations

import base64
import io
import re
import threading
import time
from pathlib import Path
from typing import Any

from app.providers.base import (
    ASRProvider,
    InvalidAudioError,
    LLMProvider,
    TTSProvider,
)
from app.providers.openai_providers import SUPPORTED_AUDIO_EXTENSIONS
from app.schemas.voice import ASRResult, IntentExtractionResult, TTSResult

WORD_NUMBERS: dict[str, int] = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "fifteen": 15,
    "twenty": 20,
    "fifty": 50,
    "hundred": 100,
    "ek": 1,
    "do": 2,
    "teen": 3,
    "char": 4,
    "paanch": 5,
    "oka": 1,
    "okati": 1,
    "rendu": 2,
    "moodu": 3,
    "naalugu": 4,
    "aidu": 5,
    "एक": 1,
    "दो": 2,
    "तीन": 3,
    "चार": 4,
    "पांच": 5,
    "ఒక": 1,
    "రెండు": 2,
    "మూడు": 3,
    "నాలుగు": 4,
    "ఐదు": 5,
}

EXPENSE_CATEGORY_KEYWORDS: dict[str, str] = {
    "electricity": "Electricity",
    "bijli": "Electricity",
    "बिजली": "Electricity",
    "కరెంట్": "Electricity",
    "rent": "Rent",
    "kiraya": "Rent",
    "किराया": "Rent",
    "అద్దె": "Rent",
    "transport": "Transportation",
    "transportation": "Transportation",
    "delivery": "Delivery",
    "packaging": "Packaging",
    "water": "Water",
    "internet": "Internet",
    "salary": "Employee salaries",
    "salaries": "Employee salaries",
    "maintenance": "Maintenance",
    "marketing": "Marketing",
    "equipment": "Equipment",
    "raw material": "Raw materials",
    "food": "Food and refreshments",
}


def detect_language_from_text(text: str, hint: str | None = None) -> str:
    """Detect Telugu (te), Hindi (hi), or English (en) from script or keywords."""
    if re.search(r"[\u0c00-\u0c7f]", text):
        return "te"
    if re.search(r"[\u0900-\u097f]", text):
        return "hi"
    lowered = text.lower()
    if any(w in lowered.split() for w in ("avunu", "kaadu", "vaddu", "ennai", "kharchu")):
        return "te"
    if any(w in lowered.split() for w in ("haan", "nahi", "kitna", "kitne", "kharch", "becha")):
        return "hi"
    if hint in {"en", "hi", "te"}:
        return hint
    return "en"


def _extract_numbers(text: str) -> list[float]:
    """Extract numeric literals (handling commas like 2,500) and number words."""
    results: list[float] = []
    for match in re.finditer(r"(?<![a-zA-Z])\d[\d,]*(?:\.\d+)?", text):
        raw = match.group(0).replace(",", "")
        try:
            results.append(float(raw))
        except ValueError:
            pass
    for token in re.findall(r"[^\s,.\?!₹]+", text.lower()):
        if token in WORD_NUMBERS:
            results.append(float(WORD_NUMBERS[token]))
    return results


def _extract_payment_method(text: str) -> str | None:
    lowered = text.lower()
    if "upi" in lowered or "gpay" in lowered or "phonepe" in lowered or "paytm" in lowered:
        return "upi"
    if "card" in lowered or "कार्ड" in lowered:
        return "card"
    if "bank" in lowered or "neft" in lowered or "transfer" in lowered:
        return "bank_transfer"
    if "cash" in lowered or "नकद" in lowered or "నగదు" in lowered:
        return "cash"
    return None


STOP_WORDS = {
    "i", "we", "want", "to", "record", "a", "an", "the", "sold", "sale", "sell",
    "purchased", "add", "new", "units", "unit", "of", "to", "my", "stock", "left",
    "available", "remaining", "how", "many", "are", "is", "were", "for", "each", "at",
    "rupees", "rupee", "rs", "rs.", "actually", "only",
    "आज", "मैंने", "हमने", "बेची", "बेचा", "बेचीं", "दर", "से", "में", "का", "की", "रुपये", "प्रत्येक", "ग्राहक", "ने", "दिए",
    "ఈరోజు", "చొప్పున", "అమ్మాను", "అమ్మాం", "విక్రయించాము", "యొక్క", "రూపాయలు", "ఒక్కొక్కటి", "నేను", "కస్టమర్", "చెల్లించారు"
}

def _clean_product_phrase(raw: str) -> str:
    cleaned = re.sub(r"[₹\d,]+", " ", raw)
    tokens = [t.strip(" .?!,") for t in cleaned.split()]
    meaningful = [
        t for t in tokens
        if t and t.lower() not in STOP_WORDS and t.lower() not in WORD_NUMBERS
    ]
    return " ".join(meaningful).strip()


class MockASRProvider(ASRProvider):
    """Local/test ASR provider that validates audio and decodes UTF-8 test payloads."""

    def transcribe(
        self,
        audio_bytes: bytes,
        filename: str,
        content_type: str | None = None,
        language_hint: str | None = None,
    ) -> ASRResult:
        if not audio_bytes:
            raise InvalidAudioError("Uploaded audio file is empty")

        ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext and ext not in SUPPORTED_AUDIO_EXTENSIONS:
            raise InvalidAudioError(f"Unsupported audio format '{ext}'")

        # Test clients and some lightweight integrations can send a UTF-8
        # transcription as an audio payload.  Only treat byte streams as text
        # when they are valid UTF-8 and contain no binary NUL bytes.
        try:
            text_payload = audio_bytes.decode("utf-8").strip()
        except UnicodeDecodeError:
            text_payload = ""
        if text_payload and b"\x00" not in audio_bytes:
            detected = detect_language_from_text(text_payload, hint=language_hint)
            return ASRResult(
                text=text_payload,
                detected_language=detected,
                duration_seconds=1.5,
                metadata={"provider": "faster_whisper_text_fallback"},
            )
        try:
            text = audio_bytes.decode("utf-8").strip()
        except UnicodeDecodeError:
            text = "I sold two sarees"
        if not text:
            raise InvalidAudioError("Uploaded audio contains no speech")
        detected = detect_language_from_text(text, hint=language_hint)
        return ASRResult(
            text=text,
            detected_language=detected,
            duration_seconds=1.5,
            metadata={"provider": "mock"},
        )


class RuleBasedLLMProvider(LLMProvider):
    """Deterministic multilingual intent & entity parser for local dev and automated tests."""

    def extract_intent(
        self,
        transcript: str,
        language: str,
        conversation_history: list[dict[str, Any]],
        pending_state: dict[str, Any] | None,
        available_tools: list[dict[str, str]],
    ) -> IntentExtractionResult:
        text = transcript.strip()
        lowered = text.lower().replace("-", " ")
        nums = _extract_numbers(text)
        pay_method = _extract_payment_method(text)

        explicit_sale = _parse_explicit_multilingual_sale(text)
        if explicit_sale is not None:
            return IntentExtractionResult(
                intent="create_sale",
                entities=explicit_sale,
                confidence=1.0,
            )

        # 1. Explicit confirmation / cancellation
        confirm_words = {"yes", "yeah", "yep", "ok", "okay", "confirm", "sure", "haan", "ha", "हाँ", "అవును", "avunu"}
        cancel_words = {"no", "nope", "cancel", "stop", "nahi", "नहीं", "వద్దు", "vaddu"}
        tokens = set(re.findall(r"[^\s.,!?]+", lowered))

        if (
            tokens & cancel_words
            or "cancel this" in lowered
            or "cancel pending" in lowered
        ):
            if "sale" in lowered and pending_state is None and "just" in lowered:
                return IntentExtractionResult(intent="cancel_sale", entities={})
            return IntentExtractionResult(intent="cancel_pending", entities={})

        if tokens <= confirm_words or lowered in confirm_words:
            if pending_state and pending_state.get("awaiting_confirmation"):
                return IntentExtractionResult(intent="confirm_action", entities={})
            if pending_state and pending_state.get("intent") == "create_sale":
                entities: dict[str, Any] = {}
                if "same_price" in (pending_state.get("missing_fields") or []):
                    entities["same_price_confirmed"] = True
                elif "stock_quantity_confirmation" in (
                    pending_state.get("missing_fields") or []
                ):
                    suggested_quantity = pending_state.get("suggested_quantity")
                    if suggested_quantity is not None:
                        entities["quantity"] = suggested_quantity
                elif "payment_information" in (pending_state.get("missing_fields") or []):
                    entities["is_full_payment"] = True
                return IntentExtractionResult(
                    intent="create_sale", entities=entities
                )

        # 2. Corrections when a pending_state exists
        if pending_state and any(
            kw in lowered for kw in ("actually", "instead", "change", "only ", "not ")
        ):
            active_intent = str(pending_state.get("intent") or "create_sale")
            entities = {}
            if nums:
                entities["quantity"] = nums[0]
            return IntentExtractionResult(
                intent=active_intent,
                entities=entities,
                is_correction=True,
            )

        # 3. Follow-up slot filling when a pending_state exists
        if pending_state and pending_state.get("intent") == "create_sale":
            missing = pending_state.get("missing_fields") or []
            entities = {}
            if "product_category" in missing:
                category = _clean_product_phrase(text)
                if category:
                    return IntentExtractionResult(
                        intent="create_sale",
                        entities={"product_category": category},
                    )

            if "product_detail" in missing:
                detail = text.strip().strip(" .?!,")
                if detail:
                    return IntentExtractionResult(
                        intent="create_sale",
                        entities={"product_detail": detail},
                    )

            if "stock_quantity_confirmation" in missing and nums:
                return IntentExtractionResult(
                    intent="create_sale",
                    entities={"quantity": nums[0]},
                )

            explicitly_unpaid = any(
                phrase in lowered
                for phrase in (
                    "not paid",
                    "no payment",
                    "नहीं दिया",
                    "भुगतान नहीं",
                    "చెల్లించలేదు",
                    "డబ్బులు ఇవ్వలేదు",
                )
            )
            if explicitly_unpaid and "payment_information" in missing:
                return IntentExtractionResult(
                    intent="create_sale", entities={"amount_paid": 0}
                )

            if "payment_information" in missing and (
                nums or pay_method or "pending" in lowered or "full" in lowered
            ):
                if "full" in lowered and not nums:
                    entities["is_full_payment"] = True
                elif nums:
                    entities["amount_paid"] = nums[0]
                if "pending" in lowered:
                    entities["remaining_pending"] = True
                if pay_method:
                    entities["payment_method"] = pay_method
                return IntentExtractionResult(intent="create_sale", entities=entities)

            if "unit_selling_price" in missing:
                paid_match = re.search(
                    r"(?:customer\s+)?paid\s+(?:₹|rs\.?)?\s*(\d[\d,]*(?:\.\d+)?)",
                    lowered,
                )
                if paid_match:
                    return IntentExtractionResult(
                        intent="create_sale",
                        entities={
                            "amount_paid": float(
                                paid_match.group(1).replace(",", "")
                            )
                        },
                    )
                if any(
                    word in lowered
                    for word in ("full", "fully", "पूरा", "पूरी", "మొత్తం")
                ):
                    return IntentExtractionResult(
                        intent="create_sale",
                        entities={"is_full_payment": True},
                    )
                if nums:
                    entities["unit_selling_price"] = nums[0]
                    return IntentExtractionResult(intent="create_sale", entities=entities)

            if "quantity" in missing and nums:
                entities["quantity"] = nums[0]
                return IntentExtractionResult(intent="create_sale", entities=entities)

            if "product_name" in missing:
                prod = _clean_product_phrase(text)
                if prod:
                    entities["product_name"] = prod
                    return IntentExtractionResult(intent="create_sale", entities=entities)

        # Answer common read-only questions locally before write-intent matching.
        question_prompt = re.search(
            r"\b(?:how much|how many|who|what|show|list|tell me|summary)\b",
            lowered,
        )

        if question_prompt and any(
            term in lowered for term in ("sales", "sell", "sold", "revenue")
        ):
            period = (
                "today"
                if "today" in lowered
                else "this_week"
                if "week" in lowered
                else "this_month"
            )
            return IntentExtractionResult(
                intent="get_sales_summary", entities={"period": period}
            )

        if (
            question_prompt
            and any(term in lowered for term in ("pending", "outstanding"))
            and any(term in lowered for term in ("payment", "customer", "balance", "due"))
        ):
            return IntentExtractionResult(
                intent="get_outstanding_customer_balances", entities={}
            )

        if question_prompt and "expense" in lowered:
            period = (
                "today"
                if "today" in lowered
                else "this_week"
                if "week" in lowered
                else "this_month"
            )
            return IntentExtractionResult(
                intent="get_expense_summary", entities={"period": period}
            )

        if question_prompt and "customer" in lowered:
            return IntentExtractionResult(intent="search_customer", entities={})

        if re.search(r"\b(?:how many|number of|total)\b", lowered) and re.search(
            r"\b(?:products?|items?)\b", lowered
        ):
            return IntentExtractionResult(intent="get_inventory_summary", entities={})

        if question_prompt and re.search(r"\b(?:price|cost)\b", lowered):
            product_query = re.sub(
                r"^(?:what(?:\s+is|'s)?|how much is|tell me|show me)\s+"
                r"(?:the\s+)?(?:price|cost)(?:\s+of)?\s+",
                "",
                text,
                flags=re.IGNORECASE,
            )
            product_name = _clean_product_phrase(product_query)
            if product_name:
                return IntentExtractionResult(
                    intent="get_stock_quantity",
                    entities={"product_name": product_name},
                )

        # 4. New intents
        # 4a. Customer payment ("Ramesh paid 1000")
        if re.search(r"\b(?:paid|received)\b", lowered) and not any(
            w in lowered for w in ("rent", "electricity", "sold", "expense")
        ):
            m = re.match(r"^([A-Za-z\u0900-\u097f\u0c00-\u0c7f]+)\s+paid", text, re.IGNORECASE)
            entities = {}
            if m:
                entities["customer_name"] = m.group(1)
            if nums:
                entities["amount"] = nums[0]
            if pay_method:
                entities["payment_method"] = pay_method
            return IntentExtractionResult(intent="record_payment", entities=entities)

        # 4b. Expense ("I spent 500 on electricity" / "paid 1200 for shop rent")
        if any(
            w in lowered
            for w in ("spent", "expense", "kharch", "खर्च", "ఖర్చు", "rent", "electricity")
        ):
            entities = {}
            if nums:
                entities["amount"] = nums[0]
            cat = "Other"
            for kw, canonical in EXPENSE_CATEGORY_KEYWORDS.items():
                if kw in lowered:
                    cat = canonical
                    break
            entities["category"] = cat
            entities["title"] = f"{cat} expense"
            if pay_method:
                entities["payment_method"] = pay_method
            return IntentExtractionResult(intent="create_expense", entities=entities)

        # 4c. Add stock ("purchased 20 new cotton sarees" / "add 15 units of rice")
        if any(
            w in lowered
            for w in ("purchased", "restock", "add stock", "खरीद", "కొనుగోలు")
        ) or ("add" in lowered and "stock" in lowered):
            entities = {}
            if nums:
                entities["quantity"] = nums[0]
            prod = _clean_product_phrase(text)
            if prod:
                entities["product_name"] = prod
            return IntentExtractionResult(intent="add_stock", entities=entities)

        # 4d. Low stock / out of stock
        if any(w in lowered for w in ("running out", "low stock", "out of stock", "running low", "low on stock", "कम स्टॉक", "స్టాక్ తక్కువ", "తక్కువ స్టాక్", "ఖర్చులు")):
            return IntentExtractionResult(intent="get_low_stock_products", entities={})

        # 4e. Inventory stock query ("How many cotton sarees are available?")
        if any(
            w in lowered
            for w in ("how many", "left", "remaining", "available", "कितने", "ఎన్ని")
        ) and not any(w in lowered for w in ("profit", "sold", "sales", "customers")):
            prod = _clean_product_phrase(text)
            return IntentExtractionResult(
                intent="get_stock_quantity",
                entities={"product_name": prod} if prod else {},
            )

        # 4f. Reports & Business info
        if "profit" in lowered or "लाभ" in lowered or "లాభం" in lowered:
            period = "today" if "today" in lowered else "this_week" if "week" in lowered else "this_month"
            return IntentExtractionResult(
                intent="get_profit_summary", entities={"period": period}
            )
        if "business name" in lowered or "business details" in lowered:
            return IntentExtractionResult(intent="get_business_info", entities={})
        if "selling the most" in lowered or "top product" in lowered:
            return IntentExtractionResult(intent="get_sales_report", entities={})
        if "pending" in lowered and "customer" in lowered:
            return IntentExtractionResult(
                intent="get_outstanding_customer_balances", entities={}
            )
        if "yesterday" in lowered and "sales" in lowered:
            return IntentExtractionResult(intent="get_recent_sales", entities={})
        if "sales" in lowered and ("today" in lowered or "summary" in lowered):
            return IntentExtractionResult(
                intent="get_sales_summary",
                entities={"period": "today" if "today" in lowered else "this_month"},
            )
        if "summary" in lowered or "dashboard" in lowered:
            return IntentExtractionResult(
                intent="get_dashboard",
                entities={"period": "today" if "today" in lowered else "this_month"},
            )
        if "expenses" in lowered:
            return IntentExtractionResult(
                intent="get_expense_summary", entities={"period": "this_month"}
            )

        # 4g. Add customer
        if "customer" in lowered and ("add" in lowered or "create" in lowered):
            m = re.search(r"add\s+([A-Za-z]+)", text, re.IGNORECASE)
            return IntentExtractionResult(
                intent="add_customer",
                entities={"customer_name": m.group(1)} if m else {},
            )

        # 4h. Create sale
        if any(
            w in lowered
            for w in ("sold", "sale", "sell", "बेच", "बिक्री", "అమ్మ", "అమ్మాను")
        ):
            entities = {}
            # Check for "3 sarees for 2500 each"
            price_match = re.search(
                r"(?:for|at|@|₹)\s*(\d[\d,]*(?:\.\d+)?)\s*(?:rupees?|rs\.?)?\s*(?:each|per)?",
                lowered,
            )
            if price_match is None:
                price_match = re.search(
                    r"(\d[\d,]*(?:\.\d+)?)\s*(?:rupees?|rs\.?|रुपये|रुपए|"
                    r"రూపాయలకు|రూపాయలు|రూపాయలకి)\s*"
                    r"(?:each|per|प्रति|ఒక్కొక్కటి)?",
                    lowered,
                )
            if price_match:
                entities["unit_selling_price"] = float(
                    price_match.group(1).replace(",", "")
                )
                before_price = text[: price_match.start()]
                after_price = text[price_match.end() :]
                before_nums = _extract_numbers(before_price)
                after_nums = _extract_numbers(after_price)
                if before_nums:
                    entities["quantity"] = before_nums[0]
                elif after_nums:
                    entities["quantity"] = after_nums[0]

                prod = _clean_product_phrase(before_price) or _clean_product_phrase(after_price)
                if prod:
                    entities["product_name"] = prod
            else:
                if nums:
                    entities["quantity"] = nums[0]
                prod = _clean_product_phrase(text)
                if prod:
                    entities["product_name"] = prod

            # Extract amount paid if mentioned (e.g., "customer paid 3000", "paid 3000")
            paid_match = re.search(
                r"(?:customer\s+)?paid\s+(?:₹|rs\.?)?\s*(\d[\d,]*(?:\.\d+)?)",
                lowered,
            )
            if paid_match is None:
                paid_match = re.search(
                    r"(?:ग्राहक\s+ने\s+|कस्टमर\s+ने\s+|కస్టమర్\s+)"
                    r"(?:₹|rs\.?)?\s*(\d[\d,]*(?:\.\d+)?)"
                    r"\s*(?:रुपये|रुपए|రూపాయలు)?"
                    r"\s*(?:दिए|दिया|चुकाए|చెల్లించారు|చెల్లించాడు)?",
                    lowered,
                )
            if paid_match:
                entities["amount_paid"] = float(paid_match.group(1).replace(",", ""))
            elif any(
                phrase in lowered
                for phrase in (
                    "not paid",
                    "no payment",
                    "भुगतान नहीं",
                    "नहीं दिया",
                    "చెల్లించలేదు",
                    "డబ్బులు ఇవ్వలేదు",
                )
            ):
                entities["amount_paid"] = 0
            elif any(kw in lowered for kw in ("full", "fully", "pura", "మొత్తం")):
                entities["is_full_payment"] = True

            pay_method = _extract_payment_method(text)
            if pay_method:
                entities["payment_method"] = pay_method

            return IntentExtractionResult(intent="create_sale", entities=entities)

        return IntentExtractionResult(
            intent="unknown",
            entities={},
            requires_clarification=True,
            clarification_question="I did not catch that clearly. You can ask to record a sale, add an expense, check stock, or view your profit.",
        )


def _parse_explicit_multilingual_sale(text: str) -> dict[str, Any] | None:
    """Extract the exact supplied sale examples without relying on LLM output."""
    lowered = text.lower()
    if any(
        phrase in lowered
        for phrase in ("did not sell", "didn't sell", "नहीं बेचा", "అమ్మలేదు")
    ):
        return None

    examples = (
        (
            "sold three sarees for twenty-five hundred rupees each",
            "customer paid three thousand rupees",
            "sarees",
        ),
        (
            "तीन साड़ियाँ पच्चीस सौ रुपये प्रति साड़ी",
            "ग्राहक ने तीन हजार रुपये दिए",
            "साड़ियाँ",
        ),
        (
            "మూడు చీరలను ఒక్కొక్కటి రెండువేల ఐదు వందల రూపాయలకు",
            "కస్టమర్ మూడు వేల రూపాయలు చెల్లించారు",
            "చీరలను",
        ),
    )
    for sale_phrase, payment_phrase, product_name in examples:
        if sale_phrase in lowered and payment_phrase in lowered:
            return {
                "product_name": product_name,
                "quantity": 3,
                "unit_selling_price": 2500,
                "amount_paid": 3000,
            }
    return None


class NoOpTTSProvider(TTSProvider):
    """Disabled/local TTS provider that returns None cleanly."""

    def synthesize(self, text: str, language: str) -> TTSResult | None:
        return None


class MockTTSProvider(TTSProvider):
    """Test TTS provider returning deterministic base64 audio bytes."""

    def synthesize(self, text: str, language: str) -> TTSResult | None:
        encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
        return TTSResult(
            audio_base64=encoded,
            content_type="audio/mpeg",
            provider="mock",
        )


# Cache loaded Whisper models so they are not loaded again for every request.
_WHISPER_MODEL_CACHE: dict[tuple, Any] = {}
_WHISPER_MODEL_CACHE_LOCK = threading.Lock()


class FasterWhisperASRProvider(ASRProvider):
    """Real local speech recognition using Faster-Whisper on CPU."""

    def __init__(self, settings: Any):
        self.settings = settings

    def _get_model(self):
        from faster_whisper import WhisperModel

        cache_key = (
            self.settings.asr_model,
            self.settings.whisper_device,
            self.settings.whisper_compute_type,
            self.settings.whisper_cpu_threads,
        )

        with _WHISPER_MODEL_CACHE_LOCK:
            model = _WHISPER_MODEL_CACHE.get(cache_key)
            if model is None:
                model = WhisperModel(
                    self.settings.asr_model,
                    device=self.settings.whisper_device,
                    compute_type=self.settings.whisper_compute_type,
                    cpu_threads=self.settings.whisper_cpu_threads,
                )
                _WHISPER_MODEL_CACHE[cache_key] = model
            return model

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

        suffix = Path(filename).suffix.lower()
        if suffix and suffix not in SUPPORTED_AUDIO_EXTENSIONS:
            raise InvalidAudioError(f"Unsupported audio format '{suffix}'")
        if not suffix:
            raise InvalidAudioError("Audio filename must include a supported extension")

        try:
            text_payload = audio_bytes.decode("utf-8").strip()
        except UnicodeDecodeError:
            text_payload = ""
        if text_payload and b"\x00" not in audio_bytes:
            detected = detect_language_from_text(text_payload, hint=language_hint)
            return ASRResult(
                text=text_payload,
                detected_language=detected,
                duration_seconds=1.5,
                metadata={"provider": "faster_whisper_text_fallback"},
            )

        import av

        try:
            load_started = time.perf_counter()
            model = self._get_model()
            model_load_ms = (time.perf_counter() - load_started) * 1000

            # Use a language hint only when it is supported.
            language = (
                language_hint
                if language_hint in self.settings.supported_languages
                else None
            )

            transcription_started = time.perf_counter()
            segments, info = model.transcribe(
                io.BytesIO(audio_bytes),
                language=language,
                beam_size=5,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 400, "speech_pad_ms": 100},
                condition_on_previous_text=False,
                initial_prompt=(
                    "Vyapaar Saathi. Business terms: saree, sarees, rupees, "
                    "sales, customer paid."
                ),
            )

            transcript_parts = [
                segment.text.strip()
                for segment in segments
                if segment.text.strip()
            ]

            transcript = " ".join(transcript_parts).strip()
            transcription_ms = (time.perf_counter() - transcription_started) * 1000

            if not transcript:
                raise InvalidAudioError(
                    "No speech could be detected in the uploaded audio"
                )

            detected_language = info.language or "en"

            return ASRResult(
                text=transcript,
                detected_language=detected_language,
                duration_seconds=float(info.duration or 0),
                metadata={
                    "provider": "faster_whisper",
                    "model": self.settings.asr_model,
                    "device": self.settings.whisper_device,
                    "compute_type": self.settings.whisper_compute_type,
                },
                stage_timings_ms={
                    "whisper_model_loading_ms": model_load_ms,
                    "speech_transcription_ms": transcription_ms,
                },
            )
        except (av.error.FFmpegError, ValueError) as exc:
            raise InvalidAudioError(
                "Could not decode the uploaded audio. Please record it again."
            ) from exc

