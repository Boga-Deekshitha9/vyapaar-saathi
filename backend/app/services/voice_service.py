from __future__ import annotations

import re
import time
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.ai_config import ai_settings
from app.models.business import Business
from app.models.business_member import BusinessMember
from app.models.user import User
from app.models.voice_conversation import VoiceConversation
from app.models.voice_request import VoiceRequest
from app.providers import (
    AIProviderError,
    ASRProvider,
    InvalidAudioError,
    LLMProvider,
    MockASRProvider,
    NoOpTTSProvider,
    OpenAIASRProvider,
    OpenAILLMProvider,
    OpenAITTSProvider,
    RuleBasedLLMProvider,
    TTSProvider,
    detect_language_from_text,
)
from app.providers.local_providers import FasterWhisperASRProvider
from app.providers.ollama_provider import OllamaLLMProvider
from app.schemas.voice import (
    IntentExtractionResult,
    ASRResult,
    VoiceAssistantResponse,
    VoiceChatRequest,
    VoiceConfirmRequest,
)
from app.services.conversation_service import (
    append_message,
    get_or_create_conversation,
)
from app.services.response_generator import (
    format_confirmation_prompt,
    format_tool_response,
)
from app.services.tool_registry import (
    TOOL_REGISTRY,
    ClarificationNeededError,
    execute_registered_tool,
    list_tool_descriptions,
    resolve_product_by_name,
    resolve_sale_product,
    resolve_sale_for_customer_payment,
    RecordPaymentToolInput,
)


@lru_cache(maxsize=1)
def get_asr_provider() -> ASRProvider:
    if ai_settings.asr_provider == "openai":
        return OpenAIASRProvider(ai_settings)

    if ai_settings.asr_provider == "faster_whisper":
        return FasterWhisperASRProvider(ai_settings)

    return MockASRProvider()


@lru_cache(maxsize=1)
def get_llm_provider() -> LLMProvider:
    if ai_settings.llm_provider == "openai":
        return OpenAILLMProvider(ai_settings)

    if ai_settings.llm_provider == "ollama":
        return OllamaLLMProvider(ai_settings)

    return RuleBasedLLMProvider()


def get_tts_provider() -> TTSProvider:
    if ai_settings.tts_provider == "openai":
        return OpenAITTSProvider(ai_settings)
    return NoOpTTSProvider()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _synthesize_safe(
    tts: TTSProvider, text: str, language: str
) -> tuple[str | None, str | None, str | None]:
    """Synthesize speech without failing the business response if TTS is unavailable."""
    try:
        res = tts.synthesize(text, language)
        if res is None:
            return None, None, None
        return res.audio_base64, res.content_type, None
    except AIProviderError as exc:
        return None, None, str(exc)


def _log_voice_request(
    db: Session,
    business_id: int,
    user_id: int,
    conv: VoiceConversation,
    transcript: str,
    detected_language: str,
    intent: str | None,
    extracted_data: dict[str, Any] | None,
    processing_status: str,
    response_text: str | None = None,
    error_message: str | None = None,
    idempotency_key: str | None = None,
) -> None:
    vr = VoiceRequest(
        business_id=business_id,
        user_id=user_id,
        conversation_id=conv.id,
        idempotency_key=idempotency_key,
        original_transcript=transcript,
        detected_language=detected_language,
        intent=intent,
        extracted_data=extracted_data,
        processing_status=processing_status,
        response_text=response_text,
        error_message=error_message,
    )
    db.add(vr)


def _question_for_missing_field(
    intent: str,
    field: str,
    language: str,
    context: dict[str, Any] | None = None,
) -> str:
    if intent == "create_sale":
        if field == "product_name":
            if language == "hi":
                return "आपने कौन सा उत्पाद बेचा?"
            if language == "te":
                return "మీరు ఏ ఉత్పత్తిని అమ్మారు?"
            return "Which product did you sell?"
        if field == "quantity":
            if language == "hi":
                return "कितने पीस या यूनिट बेचे?"
            if language == "te":
                return "ఎన్ని యూనిట్లు అమ్మారు?"
            return "How many did you sell?"
        if field == "product_category":
            return "Which available product category did you sell?"
        if field == "product_detail":
            return "Which SKU or other distinguishing product detail did you sell?"
        if field == "unit_selling_price":
            if context:
                product_name = str(context.get("product_name") or "product")
                category = str(context.get("product_category") or "")
                stock = context.get("available_stock")
                stock_text = (
                    _format_decimal(Decimal(str(stock)))
                    if stock is not None
                    else "0"
                )
                if category and category.casefold() not in product_name.casefold():
                    product_name = f"{category} {product_name}"
                if language == "en" and not product_name.casefold().endswith("s"):
                    product_name = f"{product_name}s"
                if language == "hi":
                    return (
                        f"आपके पास {product_name} के {stock_text} उपलब्ध हैं। "
                        "प्रति यूनिट बिक्री मूल्य क्या था?"
                    )
                if language == "te":
                    return (
                        f"మీ వద్ద {product_name} {stock_text} అందుబాటులో ఉన్నాయి. "
                        "ఒక్కో యూనిట్ అమ్మకపు ధర ఎంత?"
                    )
                return (
                    f"You have {stock_text} {product_name} available. "
                    "What was the selling price per unit?"
                )
            if language == "hi":
                return "प्रति यूनिट बिक्री मूल्य क्या था?"
            if language == "te":
                return "ఒక్కో యూనిట్ అమ్మకపు ధర ఎంత?"
            return "What was the selling price of each unit?"
        if field == "payment_information":
            if language == "hi":
                return "ग्राहक ने कितना भुगतान किया?"
            if language == "te":
                return "కస్టమర్ ఎంత చెల్లించారు?"
            return "How much did the customer pay?"

    if intent == "create_expense":
        if field == "amount":
            return "How much was the expense amount?"
        if field == "category":
            return "Which category is this expense for (e.g., Rent, Electricity, Transport)?"

    if intent in {"add_stock", "remove_stock"}:
        if field == "product_name":
            return "Which product would you like to update stock for?"
        if field == "quantity":
            return "How many units?"

    if intent == "record_payment":
        if field == "customer_name":
            return "Which customer made the payment?"
        if field == "amount":
            return "How much did the customer pay?"

    return f"Please provide {field.replace('_', ' ')}."


def _parse_voice_money(value: Any) -> Decimal | None:
    """Parse a numeric money value returned by the LLM.

    Common currency labels are accepted. Ambiguous text returns None so the
    conversation can ask for clarification rather than guessing.
    """
    if value is None:
        return None
    if isinstance(value, Decimal):
        parsed = value
    elif isinstance(value, (int, float)):
        parsed = Decimal(str(value))
    else:
        raw = str(value).strip().lower().replace(",", "")
        raw = raw.replace("₹", "").replace("inr", "").replace("rs.", "")
        raw = re.sub(r"\brupees?\b", "", raw).strip()
        if not re.fullmatch(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)", raw):
            return None
        try:
            parsed = Decimal(raw)
        except InvalidOperation:
            return None
    if not parsed.is_finite() or parsed < 0:
        return None
    try:
        return parsed.quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def _format_decimal(value: Decimal) -> str:
    return format(value.normalize(), "f")


def _prepare_pending_write_action(
    db: Session,
    business: Business,
    intent: str,
    entities: dict[str, Any],
    language: str,
) -> tuple[list[str], dict[str, Any] | None, dict[str, Any] | None]:
    """Validate slots for write intents and build a pending confirmation summary."""
    if intent == "create_sale":
        if not entities.get("product_name"):
            return ["product_name"], None, None

        product_category = entities.get("product_category") or entities.get("category")
        prod = resolve_sale_product(
            db=db,
            business_id=business.id,
            product_name=str(entities["product_name"]),
            product_category=(
                str(product_category) if product_category is not None else None
            ),
            product_detail=(
                str(entities["product_detail"])
                if entities.get("product_detail") is not None
                else None
            ),
            language=language,
        )

        if entities.get("quantity") is None:
            return ["quantity"], None, {
                "product_name": prod.product_name,
                "product_category": prod.category,
            }
        try:
            qty = Decimal(str(entities["quantity"]))
        except (InvalidOperation, TypeError, ValueError):
            return ["quantity"], None, {
                "product_name": prod.product_name,
                "product_category": prod.category,
            }
        if not qty.is_finite() or qty <= 0:
            return ["quantity"], None, {
                "product_name": prod.product_name,
                "product_category": prod.category,
            }

        available_stock = Decimal(prod.current_stock)
        available_stock_text = _format_decimal(available_stock)
        qty_text = _format_decimal(qty)
        if qty > available_stock:
            product_label = (
                f"{prod.category} {prod.product_name}"
                if prod.category
                and prod.category.casefold() not in prod.product_name.casefold()
                else prod.product_name
            )
            if language == "en" and not product_label.casefold().endswith("s"):
                product_label = f"{product_label}s"
            if available_stock <= 0:
                message = (
                    f"{product_label} is out of stock. Please choose another "
                    "available inventory product or category."
                )
                if language == "hi":
                    message = (
                        f"{product_label} का स्टॉक उपलब्ध नहीं है। कृपया "
                        "इन्वेंटरी में उपलब्ध दूसरा उत्पाद या श्रेणी चुनें।"
                    )
                elif language == "te":
                    message = (
                        f"{product_label} స్టాక్ లేదు. దయచేసి ఇన్వెంటరీలోని "
                        "మరొక అందుబాటులో ఉన్న ఉత్పత్తి లేదా వర్గాన్ని ఎంచుకోండి."
                    )
                raise ClarificationNeededError(message, field="product_name")

            if language == "hi":
                message = (
                    f"आपके पास केवल {available_stock_text} {product_label} उपलब्ध हैं। "
                    f"आप {qty_text} नहीं बेच सकते। क्या आप {available_stock_text} बेचना चाहेंगे?"
                )
            elif language == "te":
                message = (
                    f"మీ వద్ద {product_label} {available_stock_text} మాత్రమే ఉన్నాయి. "
                    f"{qty_text} అమ్మలేరు. {available_stock_text} అమ్మాలనుకుంటున్నారా?"
                )
            else:
                message = (
                    f"You only have {available_stock_text} {product_label} available "
                    f"in your inventory. You cannot sell {qty_text}. Would you like "
                    f"to sell {available_stock_text} instead?"
                )
            raise ClarificationNeededError(
                message,
                field="stock_quantity_confirmation",
                suggested_quantity=available_stock,
            )

        custom_price = _parse_voice_money(entities.get("unit_selling_price"))
        if entities.get("unit_selling_price") is None or custom_price is None:
            return ["unit_selling_price"], None, {
                "product_name": prod.product_name,
                "product_category": prod.category,
                "available_stock": str(available_stock),
            }

        effective_unit_price = custom_price
        total = (effective_unit_price * qty).quantize(Decimal("0.01"))

        paid_value = _parse_voice_money(entities.get("amount_paid"))
        if entities.get("amount_paid") is not None and paid_value is None:
            return ["payment_information"], None, {
                "product_name": prod.product_name,
                "product_category": prod.category,
            }
        if (
            paid_value is not None
            and paid_value > total
            and not entities.get("is_full_payment")
        ):
            raise ClarificationNeededError(
                f"The amount received cannot exceed the sale total of ₹{total}. "
                "How much did the customer pay?",
                field="payment_information",
            )
        if (
            not entities.get("is_full_payment")
            and paid_value is None
            and not entities.get("remaining_pending")
        ):
            return ["payment_information"], None, {
                "product_name": prod.product_name,
                "product_category": prod.category,
            }
        paid = (
            total
            if entities.get("is_full_payment")
            else (
                paid_value
                if paid_value is not None
                else Decimal("0.00")
            )
        )
        due = max(Decimal("0.00"), total - paid)
        tool_args = {
            "product_id": prod.id,
            "product_name": prod.product_name,
            "product_category": prod.category,
            "quantity": str(qty),
            "unit_selling_price": str(custom_price),
            "amount_paid": str(paid),
            "is_full_payment": bool(entities.get("is_full_payment")),
            "payment_method": entities.get("payment_method", "cash"),
            "customer_name": entities.get("customer_name"),
        }
        summary = {
            "action": "create_sale",
            "product_name": prod.product_name,
            "product_category": prod.category,
            "quantity": str(qty),
            "unit_selling_price": str(effective_unit_price),
            "total_amount": str(total),
            "amount_paid": str(paid),
            "balance_due": str(due),
        }
        return [], tool_args, summary

    if intent == "create_expense":
        missing = []
        if entities.get("amount") is None:
            missing.append("amount")
        if missing:
            return missing, None, None
        amt = Decimal(str(entities["amount"])).quantize(Decimal("0.01"))
        cat = str(entities.get("category") or "Other")
        title = str(entities.get("title") or f"{cat} expense")
        tool_args = {
            "title": title,
            "category": cat,
            "amount": str(amt),
            "payment_method": entities.get("payment_method", "cash"),
        }
        summary = {"action": "create_expense", "category": cat, "amount": str(amt)}
        return [], tool_args, summary

    if intent in {"add_stock", "remove_stock"}:
        missing = []
        if not entities.get("product_name") and not entities.get("product_id"):
            missing.append("product_name")
        if entities.get("quantity") is None:
            missing.append("quantity")
        if missing:
            return missing, None, None
        prod = resolve_product_by_name(db, business.id, str(entities["product_name"]))
        qty = Decimal(str(entities["quantity"]))
        tool_args = {
            "product_id": prod.id,
            "product_name": prod.product_name,
            "quantity": str(qty),
        }
        summary = {"action": intent, "product_name": prod.product_name, "quantity": str(qty)}
        return [], tool_args, summary

    if intent == "record_payment":
        missing = []
        if not entities.get("customer_name") and not entities.get("customer_id"):
            missing.append("customer_name")
        if entities.get("amount") is None:
            missing.append("amount")
        if missing:
            return missing, None, None
        amt = Decimal(str(entities["amount"])).quantize(Decimal("0.01"))
        pay_input = RecordPaymentToolInput(
            customer_name=entities.get("customer_name"),
            customer_id=entities.get("customer_id"),
            sale_id=entities.get("sale_id"),
            amount=amt,
            payment_method=entities.get("payment_method", "cash"),
        )
        cust, sale = resolve_sale_for_customer_payment(db, business.id, pay_input)
        tool_args = {
            "customer_id": cust.id,
            "customer_name": cust.customer_name,
            "sale_id": sale.id,
            "amount": str(amt),
            "payment_method": pay_input.payment_method,
        }
        summary = {
            "action": "record_payment",
            "customer_name": cust.customer_name,
            "invoice_number": sale.invoice_number,
            "amount": str(amt),
        }
        return [], tool_args, summary

    return [], entities, {"action": intent, **entities}


def _execute_confirmed_pending(
    db: Session,
    business: Business,
    membership: BusinessMember,
    user: User,
    conv: VoiceConversation,
    language: str,
    tts: TTSProvider,
    idempotency_key: str | None = None,
) -> VoiceAssistantResponse:
    """Execute the pending confirmation bound to conv, user, and business."""
    pending = conv.pending_state or {}
    tool_name = pending.get("intent")
    tool_args = pending.get("tool_args") or {}

    result = execute_registered_tool(
        db=db,
        business=business,
        membership=membership,
        user=user,
        tool_name=str(tool_name),
        raw_arguments=tool_args,
    )
    reply_text = format_tool_response(str(tool_name), result, language)
    conv.status = "completed"
    conv.pending_state = None
    conv.pending_confirmation_id = None
    conv.pending_confirmation_expires_at = None
    append_message(conv, "assistant", reply_text, language)

    audio_b64, audio_ct, tts_err = _synthesize_safe(tts, reply_text, language)
    response_obj = VoiceAssistantResponse(
        conversation_id=conv.session_uuid,
        transcribed_text="confirmed",
        detected_language=language,
        response_language=language,
        recognized_intent=str(tool_name),
        assistant_response=reply_text,
        action_executed=True,
        action_result=result,
        audio_base64=audio_b64,
        audio_content_type=audio_ct,
        tts_error=tts_err,
    )
    if idempotency_key:
        conv.last_idempotency_key = idempotency_key
        conv.last_idempotency_response = response_obj.model_dump()

    _log_voice_request(
        db,
        business.id,
        user.id,
        conv,
        transcript="confirm",
        detected_language=language,
        intent=str(tool_name),
        extracted_data=tool_args,
        processing_status="executed",
        response_text=reply_text,
        idempotency_key=idempotency_key,
    )
    db.add(conv)
    db.commit()
    return response_obj


def _handle_text_turn_impl(
    db: Session,
    business: Business,
    membership: BusinessMember,
    user: User,
    payload: VoiceChatRequest,
    llm: LLMProvider | None = None,
    tts: TTSProvider | None = None,
    stage_timings_ms: dict[str, float] | None = None,
) -> VoiceAssistantResponse:
    """Process one conversational turn (shared by /voice/chat and /voice/process)."""
    llm_provider = llm or get_llm_provider()
    tts_provider = tts or get_tts_provider()

    conv = get_or_create_conversation(
        db=db,
        business_id=business.id,
        user_id=user.id,
        session_uuid=payload.conversation_id,
        preferred_language=payload.language or business.preferred_language or "en",
        for_update=True,
    )

    if (
        payload.idempotency_key
        and conv.last_idempotency_key == payload.idempotency_key
        and conv.last_idempotency_response is not None
    ):
        return VoiceAssistantResponse.model_validate(conv.last_idempotency_response)

    detected_lang = payload.language or detect_language_from_text(
        payload.message, hint=conv.preferred_language
    )
    conv.detected_language = detected_lang
    response_lang = payload.language or detected_lang or conv.preferred_language
    conv.preferred_language = response_lang
    append_message(conv, "user", payload.message, detected_lang)

    timings = stage_timings_ms if stage_timings_ms is not None else {}
    extraction_started = time.perf_counter()
    rule_started = time.perf_counter()
    tool_descriptions = list_tool_descriptions()
    rule_extraction = RuleBasedLLMProvider().extract_intent(
        transcript=payload.message,
        language=detected_lang,
        conversation_history=conv.messages or [],
        pending_state=conv.pending_state,
        available_tools=tool_descriptions,
    )
    timings["rule_parser_ms"] = (time.perf_counter() - rule_started) * 1000

    deterministic_intents = {
        "create_sale",
        "create_expense",
        "add_stock",
        "remove_stock",
        "record_payment",
        "get_stock_quantity",
        "get_profit_summary",
        "get_sales_summary",
        "get_dashboard",
        "get_expense_summary",
        "get_low_stock_products",
        "get_inventory_summary",
        "search_product",
        "search_customer",
        "get_outstanding_customer_balances",
        "confirm_action",
        "cancel_pending",
    }
    used_ollama = False
    if rule_extraction.intent in deterministic_intents or isinstance(
        llm_provider, RuleBasedLLMProvider
    ):
        extraction = rule_extraction
    else:
        llm_started = time.perf_counter()
        try:
            extraction = llm_provider.extract_intent(
                transcript=payload.message,
                language=detected_lang,
                conversation_history=conv.messages or [],
                pending_state=conv.pending_state,
                available_tools=tool_descriptions,
            )
            used_ollama = isinstance(llm_provider, OllamaLLMProvider)
        except AIProviderError as exc:
            if not isinstance(llm_provider, RuleBasedLLMProvider):
                extraction = rule_extraction
            else:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=str(exc),
                ) from exc
        finally:
            llm_elapsed = (time.perf_counter() - llm_started) * 1000
            timings["llm_inference_ms"] = llm_elapsed
            if used_ollama or isinstance(llm_provider, OllamaLLMProvider):
                timings["ollama_inference_ms"] = llm_elapsed

        if extraction.intent in {"unknown", "clarify_response"}:
            extraction = rule_extraction
        elif rule_extraction.intent == extraction.intent:
            merged_entities = dict(rule_extraction.entities)
            merged_entities.update({
                key: value
                for key, value in extraction.entities.items()
                if value is not None
            })
            extraction.entities = merged_entities

    timings["intent_extraction_ms"] = (
        time.perf_counter() - extraction_started
    ) * 1000

    intent = extraction.intent
        # Restore the original intent when the user answers a clarification.
    if intent == "clarify_response":
        pending_intent = (conv.pending_state or {}).get("intent")

        if (
            conv.status == "awaiting_clarification"
            and pending_intent in TOOL_REGISTRY
        ):
            intent = pending_intent
        else:
            intent = "unknown"

    # Handle explicit cancellation of pending operation
    if intent == "cancel_pending":
        conv.status = "cancelled"
        conv.pending_state = None
        conv.pending_confirmation_id = None
        conv.pending_confirmation_expires_at = None
        reply = "The pending operation has been cancelled. Nothing was recorded."
        append_message(conv, "assistant", reply, response_lang)
        _log_voice_request(
            db,
            business.id,
            user.id,
            conv,
            payload.message,
            detected_lang,
            "cancel_pending",
            {},
            "cancelled",
            reply,
            idempotency_key=payload.idempotency_key,
        )
        db.add(conv)
        db.commit()
        return VoiceAssistantResponse(
            conversation_id=conv.session_uuid,
            transcribed_text=payload.message,
            detected_language=detected_lang,
            response_language=response_lang,
            recognized_intent="cancel_pending",
            assistant_response=reply,
        )

    # Handle conversational confirmation ("yes")
    if intent == "confirm_action" and conv.pending_confirmation_id:
        if (
            conv.pending_confirmation_expires_at is not None
            and _ensure_aware(conv.pending_confirmation_expires_at) < _utcnow()
        ):
            conv.status = "active"
            conv.pending_state = None
            conv.pending_confirmation_id = None
            conv.pending_confirmation_expires_at = None
            db.add(conv)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Pending confirmation has expired. Please repeat your request.",
            )
        return _execute_confirmed_pending(
            db,
            business,
            membership,
            user,
            conv,
            response_lang,
            tts_provider,
            idempotency_key=payload.idempotency_key,
        )

    if intent == "unknown" or (
        extraction.requires_clarification and intent not in TOOL_REGISTRY
    ):
        reply = extraction.clarification_question or (
            "I did not understand that. Please try asking about sales, stock, expenses, or profit."
        )
        conv.status = "awaiting_clarification"
        append_message(conv, "assistant", reply, response_lang)
        _log_voice_request(
            db,
            business.id,
            user.id,
            conv,
            payload.message,
            detected_lang,
            intent,
            extraction.entities,
            "clarification_needed",
            reply,
        )
        db.add(conv)
        db.commit()
        return VoiceAssistantResponse(
            conversation_id=conv.session_uuid,
            transcribed_text=payload.message,
            detected_language=detected_lang,
            response_language=response_lang,
            recognized_intent=intent,
            assistant_response=reply,
            requires_clarification=True,
        )

    tool = TOOL_REGISTRY.get(intent)
    if tool is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported intent: '{intent}'",
        )

    # Merge entities into pending_state if continuing or correcting the same intent
    merged_entities: dict[str, Any] = {}
    if conv.pending_state and conv.pending_state.get("intent") == intent:
        merged_entities.update(conv.pending_state.get("entities") or {})
    merged_entities.update(
        {k: v for k, v in extraction.entities.items() if v is not None}
    )

    if tool.requires_confirmation:
        matching_started = time.perf_counter()
        try:
            missing, tool_args, summary = _prepare_pending_write_action(
                db, business, intent, merged_entities, response_lang
            )
        except ClarificationNeededError as exc:
            timings["business_product_matching_ms"] = (
                time.perf_counter() - matching_started
            ) * 1000
            conv.status = "awaiting_clarification"
            conv.current_intent = intent
            conv.pending_state = {
                "intent": intent,
                "entities": merged_entities,
                "missing_fields": [exc.field],
                "suggested_quantity": (
                    str(exc.suggested_quantity)
                    if exc.suggested_quantity is not None
                    else None
                ),
            }
            append_message(conv, "assistant", exc.message, response_lang)
            _log_voice_request(
                db,
                business.id,
                user.id,
                conv,
                payload.message,
                detected_lang,
                intent,
                merged_entities,
                "awaiting_clarification",
                exc.message,
            )
            db.add(conv)
            db.commit()
            return VoiceAssistantResponse(
                conversation_id=conv.session_uuid,
                transcribed_text=payload.message,
                detected_language=detected_lang,
                response_language=response_lang,
                recognized_intent=intent,
                assistant_response=exc.message,
                requires_clarification=True,
            )
        timings["business_product_matching_ms"] = (
            time.perf_counter() - matching_started
        ) * 1000

        if missing:
            question = _question_for_missing_field(
                intent, missing[0], response_lang, summary
            )
            conv.status = "awaiting_clarification"
            conv.current_intent = intent
            conv.pending_state = {
                "intent": intent,
                "entities": merged_entities,
                "missing_fields": missing,
                "question_context": summary,
                "awaiting_confirmation": False,
            }
            append_message(conv, "assistant", question, response_lang)
            _log_voice_request(
                db,
                business.id,
                user.id,
                conv,
                payload.message,
                detected_lang,
                intent,
                merged_entities,
                "awaiting_clarification",
                question,
            )
            db.add(conv)
            db.commit()
            return VoiceAssistantResponse(
                conversation_id=conv.session_uuid,
                transcribed_text=payload.message,
                detected_language=detected_lang,
                response_language=response_lang,
                recognized_intent=intent,
                assistant_response=question,
                requires_clarification=True,
            )

        assert summary is not None and tool_args is not None
        conf_id = uuid.uuid4().hex
        conf_prompt = format_confirmation_prompt(intent, summary, response_lang)
        conv.status = "awaiting_confirmation"
        conv.current_intent = intent
        conv.pending_confirmation_id = conf_id
        conv.pending_confirmation_expires_at = _utcnow() + timedelta(
            minutes=ai_settings.confirmation_ttl_minutes
        )
        conv.pending_state = {
            "intent": intent,
            "entities": merged_entities,
            "tool_args": tool_args,
            "summary": summary,
            "missing_fields": [],
            "awaiting_confirmation": True,
        }
        append_message(conv, "assistant", conf_prompt, response_lang)
        _log_voice_request(
            db,
            business.id,
            user.id,
            conv,
            payload.message,
            detected_lang,
            intent,
            merged_entities,
            "awaiting_confirmation",
            conf_prompt,
        )
        db.add(conv)
        db.commit()
        audio_b64, audio_ct, tts_err = _synthesize_safe(
            tts_provider, conf_prompt, response_lang
        )
        return VoiceAssistantResponse(
            conversation_id=conv.session_uuid,
            transcribed_text=payload.message,
            detected_language=detected_lang,
            response_language=response_lang,
            recognized_intent=intent,
            assistant_response=conf_prompt,
            confirmation_pending=True,
            confirmation_id=conf_id,
            pending_action_summary=summary,
            audio_base64=audio_b64,
            audio_content_type=audio_ct,
            tts_error=tts_err,
        )

    # Read-only tool -> execute immediately
    try:
        result = execute_registered_tool(
            db, business, membership, user, intent, merged_entities
        )
    except ClarificationNeededError as exc:
        conv.status = "awaiting_clarification"
        append_message(conv, "assistant", exc.message, response_lang)
        db.add(conv)
        db.commit()
        return VoiceAssistantResponse(
            conversation_id=conv.session_uuid,
            transcribed_text=payload.message,
            detected_language=detected_lang,
            response_language=response_lang,
            recognized_intent=intent,
            assistant_response=exc.message,
            requires_clarification=True,
        )

    reply_text = format_tool_response(intent, result, response_lang)
    conv.status = "completed"
    conv.current_intent = intent
    conv.pending_state = None
    append_message(conv, "assistant", reply_text, response_lang)
    _log_voice_request(
        db,
        business.id,
        user.id,
        conv,
        payload.message,
        detected_lang,
        intent,
        merged_entities,
        "executed",
        reply_text,
        idempotency_key=payload.idempotency_key,
    )
    db.add(conv)
    db.commit()
    audio_b64, audio_ct, tts_err = _synthesize_safe(
        tts_provider, reply_text, response_lang
    )
    return VoiceAssistantResponse(
        conversation_id=conv.session_uuid,
        transcribed_text=payload.message,
        detected_language=detected_lang,
        response_language=response_lang,
        recognized_intent=intent,
        assistant_response=reply_text,
        action_executed=True,
        action_result=result,
        audio_base64=audio_b64,
        audio_content_type=audio_ct,
        tts_error=tts_err,
    )


def handle_confirmation(
    db: Session,
    business: Business,
    membership: BusinessMember,
    user: User,
    payload: VoiceConfirmRequest,
    tts: TTSProvider | None = None,
) -> VoiceAssistantResponse:
    """Explicitly confirm or reject a pending operation via /voice/confirm."""
    tts_provider = tts or get_tts_provider()
    conv = get_or_create_conversation(
        db,
        business_id=business.id,
        user_id=user.id,
        session_uuid=payload.conversation_id,
        for_update=True,
    )

    if (
        payload.idempotency_key
        and conv.last_idempotency_key == payload.idempotency_key
        and conv.last_idempotency_response is not None
    ):
        return VoiceAssistantResponse.model_validate(conv.last_idempotency_response)

    if (
        conv.pending_confirmation_id != payload.confirmation_id
        or conv.pending_state is None
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No matching pending confirmation found for this conversation",
        )

    if (
        conv.pending_confirmation_expires_at is not None
        and _ensure_aware(conv.pending_confirmation_expires_at) < _utcnow()
    ):
        conv.status = "active"
        conv.pending_state = None
        conv.pending_confirmation_id = None
        conv.pending_confirmation_expires_at = None
        db.add(conv)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confirmation has expired. Nothing was recorded.",
        )

    lang = conv.preferred_language or conv.detected_language or "en"
    if not payload.confirmed:
        conv.status = "cancelled"
        conv.pending_state = None
        conv.pending_confirmation_id = None
        conv.pending_confirmation_expires_at = None
        reply = "The pending operation has been cancelled. Nothing was recorded."
        append_message(conv, "assistant", reply, lang)
        db.add(conv)
        db.commit()
        return VoiceAssistantResponse(
            conversation_id=conv.session_uuid,
            transcribed_text="rejected",
            detected_language=lang,
            response_language=lang,
            recognized_intent="cancel_pending",
            assistant_response=reply,
        )

    return _execute_confirmed_pending(
        db,
        business,
        membership,
        user,
        conv,
        lang,
        tts_provider,
        idempotency_key=payload.idempotency_key,
    )


def handle_voice_audio(
    db: Session,
    business: Business,
    membership: BusinessMember,
    user: User,
    audio_bytes: bytes,
    filename: str,
    content_type: str | None = None,
    conversation_id: str | None = None,
    language_hint: str | None = None,
    idempotency_key: str | None = None,
    asr: ASRProvider | None = None,
    llm: LLMProvider | None = None,
    tts: TTSProvider | None = None,
) -> VoiceAssistantResponse:
    """Transcribe audio with ASR and pass through the conversational intent & tool pipeline."""
    asr_result = transcribe_audio_bytes(
        audio_bytes=audio_bytes,
        filename=filename,
        content_type=content_type,
        language_hint=language_hint,
        asr=asr,
    )
    return handle_text_turn(
        db=db,
        business=business,
        membership=membership,
        user=user,
        payload=VoiceChatRequest(
            business_id=business.id,
            message=asr_result.text,
            conversation_id=conversation_id,
            language=asr_result.detected_language
            if asr_result.detected_language in {"en", "hi", "te"}
            else None,
            idempotency_key=idempotency_key,
        ),
        llm=llm,
        tts=tts,
        stage_timings_ms=asr_result.stage_timings_ms,
    )


def transcribe_audio_bytes(
    audio_bytes: bytes,
    filename: str,
    content_type: str | None = None,
    language_hint: str | None = None,
    asr: ASRProvider | None = None,
) -> ASRResult:
    """Transcribe one upload and surface provider timings with the transcript."""
    asr_provider = asr or get_asr_provider()
    try:
        return asr_provider.transcribe(
            audio_bytes=audio_bytes,
            filename=filename,
            content_type=content_type,
            language_hint=language_hint,
        )
    except InvalidAudioError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except AIProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


def handle_text_turn(
    db: Session,
    business: Business,
    membership: BusinessMember,
    user: User,
    payload: VoiceChatRequest,
    llm: LLMProvider | None = None,
    tts: TTSProvider | None = None,
    stage_timings_ms: dict[str, float] | None = None,
) -> VoiceAssistantResponse:
    """Run one conversational turn and attach measured processing durations."""
    timings = dict(stage_timings_ms or {})
    started = time.perf_counter()
    response = _handle_text_turn_impl(
        db=db,
        business=business,
        membership=membership,
        user=user,
        payload=payload,
        llm=llm,
        tts=tts,
        stage_timings_ms=timings,
    )
    timings["total_response_ms"] = (time.perf_counter() - started) * 1000
    response.stage_timings_ms = timings
    return response
