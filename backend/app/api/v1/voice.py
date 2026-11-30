from __future__ import annotations

import time

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.ai_config import ai_settings
from app.database.connection import get_db
from app.models.business import Business
from app.models.business_member import BusinessMember
from app.models.user import User
from app.schemas.voice import (
    ASRResult,
    LanguagePreferenceUpdate,
    VoiceAssistantResponse,
    VoiceChatRequest,
    VoiceConfirmRequest,
    VoiceConversationDetail,
    VoiceConversationSummary,
)
from app.services.business_service import get_business_with_membership
from app.services.conversation_service import (
    get_user_conversation,
    list_user_conversations,
    update_conversation_language,
)
from app.services.voice_service import (
    handle_confirmation,
    handle_text_turn,
    handle_voice_audio,
    transcribe_audio_bytes,
)

router = APIRouter(prefix="/voice", tags=["Voice Assistant"])


def _resolve_business_context(
    db: Session, user: User, business_id: int
) -> tuple[Business, BusinessMember]:
    context = get_business_with_membership(db, user.id, business_id)
    if context is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Business not found",
        )
    return context


@router.post(
    "/transcribe",
    response_model=ASRResult,
    status_code=status.HTTP_200_OK,
    summary="Transcribe voice audio",
    description="Transcribes an audio upload without processing its business intent.",
)
async def transcribe_voice_audio(
    business_id: int = Form(...),
    audio: UploadFile = File(...),
    language_hint: str | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ASRResult:
    _resolve_business_context(db, current_user, business_id)
    started = time.perf_counter()
    audio_bytes = await audio.read(ai_settings.max_audio_size_bytes + 1)
    if len(audio_bytes) > ai_settings.max_audio_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Audio file exceeds the configured size limit",
        )
    read_ms = (time.perf_counter() - started) * 1000
    result = transcribe_audio_bytes(
        audio_bytes=audio_bytes,
        filename=audio.filename or "audio.wav",
        content_type=audio.content_type,
        language_hint=language_hint,
    )
    result.stage_timings_ms["audio_read_ms"] = read_ms
    result.stage_timings_ms["backend_total_ms"] = (
        time.perf_counter() - started
    ) * 1000
    return result


@router.post(
    "/process",
    response_model=VoiceAssistantResponse,
    status_code=status.HTTP_200_OK,
    summary="Process voice audio input",
    description=(
        "Accepts an audio file, transcribes speech (Telugu/Hindi/English), "
        "extracts business intent, manages multi-turn conversation state, "
        "requests confirmation for write operations, and returns text + optional TTS audio."
    ),
)
async def process_voice_audio(
    business_id: int = Form(...),
    audio: UploadFile = File(...),
    conversation_id: str | None = Form(default=None),
    language_hint: str | None = Form(default=None),
    idempotency_key: str | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VoiceAssistantResponse:
    started = time.perf_counter()
    business, membership = _resolve_business_context(db, current_user, business_id)
    audio_read_started = time.perf_counter()
    audio_bytes = await audio.read(ai_settings.max_audio_size_bytes + 1)
    if len(audio_bytes) > ai_settings.max_audio_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Audio file exceeds the configured size limit",
        )
    response = handle_voice_audio(
        db=db,
        business=business,
        membership=membership,
        user=current_user,
        audio_bytes=audio_bytes,
        filename=audio.filename or "audio.wav",
        content_type=audio.content_type,
        conversation_id=conversation_id,
        language_hint=language_hint,
        idempotency_key=idempotency_key,
    )
    response.stage_timings_ms["audio_read_ms"] = (
        time.perf_counter() - audio_read_started
    ) * 1000
    response.stage_timings_ms["backend_total_ms"] = (
        time.perf_counter() - started
    ) * 1000
    return response


@router.post(
    "/chat",
    response_model=VoiceAssistantResponse,
    status_code=status.HTTP_200_OK,
    summary="Process text-based assistant message",
    description=(
        "Executes the exact same intent extraction, multi-turn conversation, "
        "confirmation, and tool-execution pipeline using text input."
    ),
)
def chat_with_assistant(
    payload: VoiceChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VoiceAssistantResponse:
    business, membership = _resolve_business_context(
        db, current_user, payload.business_id
    )
    return handle_text_turn(
        db=db,
        business=business,
        membership=membership,
        user=current_user,
        payload=payload,
    )


@router.post(
    "/confirm",
    response_model=VoiceAssistantResponse,
    status_code=status.HTTP_200_OK,
    summary="Confirm or reject a pending action",
    description=(
        "Explicitly confirms or cancels the pending write operation tied to "
        "the authenticated user, business, and conversation."
    ),
)
def confirm_pending_action(
    payload: VoiceConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VoiceAssistantResponse:
    business, membership = _resolve_business_context(
        db, current_user, payload.business_id
    )
    return handle_confirmation(
        db=db,
        business=business,
        membership=membership,
        user=current_user,
        payload=payload,
    )


@router.get(
    "/conversations",
    response_model=list[VoiceConversationSummary],
    status_code=status.HTTP_200_OK,
    summary="List assistant conversations",
    description="Lists conversation sessions owned by the authenticated user for a business.",
)
def list_conversations(
    business_id: int = Query(...),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[VoiceConversationSummary]:
    business, _ = _resolve_business_context(db, current_user, business_id)
    items = list_user_conversations(
        db, business_id=business.id, user_id=current_user.id, skip=skip, limit=limit
    )
    return [VoiceConversationSummary.model_validate(c) for c in items]


@router.get(
    "/conversations/{conversation_id}",
    response_model=VoiceConversationDetail,
    status_code=status.HTTP_200_OK,
    summary="Get conversation details",
    description="Returns full message history and pending state for a user's conversation.",
)
def get_conversation_details(
    conversation_id: str,
    business_id: int = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VoiceConversationDetail:
    business, _ = _resolve_business_context(db, current_user, business_id)
    conv = get_user_conversation(
        db,
        business_id=business.id,
        user_id=current_user.id,
        session_uuid=conversation_id,
    )
    return VoiceConversationDetail.model_validate(conv)


@router.put(
    "/conversations/{conversation_id}/language",
    response_model=VoiceConversationSummary,
    status_code=status.HTTP_200_OK,
    summary="Update preferred assistant language",
    description="Updates the preferred assistant response language (en, hi, or te) for a conversation.",
)
def update_language_preference(
    conversation_id: str,
    payload: LanguagePreferenceUpdate,
    business_id: int = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VoiceConversationSummary:
    business, _ = _resolve_business_context(db, current_user, business_id)
    conv = update_conversation_language(
        db,
        business_id=business.id,
        user_id=current_user.id,
        session_uuid=conversation_id,
        preferred_language=payload.preferred_language,
    )
    return VoiceConversationSummary.model_validate(conv)
