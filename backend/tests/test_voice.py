"""Automated tests for Milestone 8: AI Voice-First Business Management Engine."""
from __future__ import annotations

import os
import sys
from io import BytesIO
from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.core.ai_config import AISettings, ai_settings  # noqa: E402
from app.database.connection import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.business import Business  # noqa: E402
from app.models.business_member import BusinessMember  # noqa: E402
from app.models.customer import Customer  # noqa: E402
from app.models.expense import Expense  # noqa: E402
from app.models.payment import Payment  # noqa: E402
from app.models.product import Product  # noqa: E402
from app.models.sale import Sale  # noqa: E402
from app.models.sale_item import SaleItem  # noqa: E402
from app.models.stock_movement import StockMovement  # noqa: E402
from app.models.user import User  # noqa: E402
from app.models.voice_conversation import VoiceConversation  # noqa: E402
from app.models.voice_request import VoiceRequest  # noqa: E402
from app.providers.base import AIProviderError, AIProviderTimeoutError  # noqa: E402
from app.providers.openai_providers import OpenAIASRProvider, OpenAILLMProvider  # noqa: E402
from app.providers.local_providers import FasterWhisperASRProvider  # noqa: E402
import app.providers.local_providers as local_providers  # noqa: E402

TEST_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autoflush=False,
    autocommit=False,
)

TABLES = [
    User.__table__,
    Business.__table__,
    BusinessMember.__table__,
    Customer.__table__,
    Product.__table__,
    StockMovement.__table__,
    Sale.__table__,
    SaleItem.__table__,
    Payment.__table__,
    Expense.__table__,
    VoiceConversation.__table__,
    VoiceRequest.__table__,
]


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create isolated in-memory tables for voice assistant tests."""
    for table in TABLES:
        table.create(bind=test_engine, checkfirst=True)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        for table in reversed(TABLES):
            table.drop(bind=test_engine, checkfirst=True)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to the isolated test database session."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _create_user_and_login(
    client: TestClient,
    name: str = "Sita Lakshmi",
    email: str = "sita@example.com",
    password: str = "Vyapaar123",
) -> tuple[int, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return login.json()["user_id"], login.json()["access_token"]


def _create_business(
    client: TestClient,
    token: str,
    name: str = "Sita Silk Emporium",
    preferred_language: str = "en",
) -> int:
    resp = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_name": name,
            "business_type": "Saree shop",
            "phone": "+91 9876543210",
            "preferred_language": preferred_language,
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def _create_product(
    client: TestClient,
    token: str,
    biz_id: int,
    name: str = "Cotton Saree",
    sku: str = "CS-01",
    purchase_price: str = "1500.00",
    selling_price: str = "2500.00",
    stock: str = "10.000",
    category: str | None = None,
    description: str | None = None,
) -> dict:
    resp = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "product_name": name,
            "category": category,
            "description": description,
            "sku": sku,
            "unit": "piece",
            "purchase_price": purchase_price,
            "selling_price": selling_price,
            "current_stock": stock,
            "low_stock_threshold": "3.000",
        },
    )
    assert resp.status_code == 201
    return resp.json()


def _voice_chat(
    client: TestClient,
    token: str,
    business_id: int,
    message: str,
    conversation_id: str | None = None,
    language: str | None = None,
):
    payload = {"business_id": business_id, "message": message}
    if conversation_id:
        payload["conversation_id"] = conversation_id
    if language:
        payload["language"] = language
    return client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
    )


def _confirm_voice_action(
    client: TestClient,
    token: str,
    business_id: int,
    conversation_id: str,
    confirmation_id: str,
    idempotency_key: str,
):
    return client.post(
        "/api/v1/voice/confirm",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_id": business_id,
            "conversation_id": conversation_id,
            "confirmation_id": confirmation_id,
            "confirmed": True,
            "idempotency_key": idempotency_key,
        },
    )


# ---------------------------------------------------------------------------
# Scenario 1: Complete sale through multi-turn conversation + idempotency
# ---------------------------------------------------------------------------


def test_scenario_1_complete_sale_conversation_and_idempotency(
    client: TestClient, db_session: Session
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = _create_product(client, token, biz_id)

    # Turn 1: the transaction price is required before payment details.
    t1 = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_id": biz_id,
            "message": "I sold three cotton sarees for 2500 each.",
        },
    )
    assert t1.status_code == 200
    d1 = t1.json()
    conv_id = d1["conversation_id"]
    assert d1["requires_clarification"] is True
    assert d1["recognized_intent"] == "create_sale"

    # Turn 2: "₹5,000 cash and the rest pending" -> asks confirmation
    t2 = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_id": biz_id,
            "conversation_id": conv_id,
            "message": "5000 in cash. The rest is pending.",
        },
    )
    assert t2.status_code == 200
    d2 = t2.json()
    assert d2["confirmation_pending"] is True
    conf_id = d2["confirmation_id"]
    assert Decimal(d2["pending_action_summary"]["total_amount"]) == Decimal("7500.00")
    assert Decimal(d2["pending_action_summary"]["amount_paid"]) == Decimal("5000.00")
    assert Decimal(d2["pending_action_summary"]["balance_due"]) == Decimal("2500.00")

    # Turn 3: Confirm via /voice/confirm with idempotency_key
    t3 = client.post(
        "/api/v1/voice/confirm",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_id": biz_id,
            "conversation_id": conv_id,
            "confirmation_id": conf_id,
            "confirmed": True,
            "idempotency_key": "sale-confirm-1",
        },
    )
    assert t3.status_code == 200
    d3 = t3.json()
    assert d3["action_executed"] is True
    assert Decimal(d3["action_result"]["total_amount"]) == Decimal("7500.00")
    assert Decimal(d3["action_result"]["remaining_stock"]) == Decimal("7.000")

    # Duplicate retry with same idempotency_key returns cached response, no 2nd sale
    retry = client.post(
        "/api/v1/voice/confirm",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_id": biz_id,
            "conversation_id": conv_id,
            "confirmation_id": conf_id,
            "confirmed": True,
            "idempotency_key": "sale-confirm-1",
        },
    )
    assert retry.status_code == 200
    sales_count = len(db_session.execute(select(Sale)).scalars().all())
    assert sales_count == 1


# ---------------------------------------------------------------------------
# Scenario 2, 3, 4: Expense, Inventory Query, Add Inventory
# ---------------------------------------------------------------------------


def test_scenario_2_3_4_expense_inventory_query_and_add_stock(
    client: TestClient, db_session: Session
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    _create_product(client, token, biz_id, stock="10.000")

    # Scenario 2: Expense
    exp_chat = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"business_id": biz_id, "message": "I spent ₹500 on electricity."},
    ).json()
    assert exp_chat["confirmation_pending"] is True

    exp_conf = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_id": biz_id,
            "conversation_id": exp_chat["conversation_id"],
            "message": "yes",
        },
    ).json()
    assert exp_conf["action_executed"] is True
    assert Decimal(exp_conf["action_result"]["amount"]) == Decimal("500.00")
    assert len(db_session.execute(select(Expense)).scalars().all()) == 1

    # Scenario 3: Inventory query (no confirmation needed)
    inv_q = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"business_id": biz_id, "message": "How many cotton sarees are available?"},
    ).json()
    assert inv_q["action_executed"] is True
    assert Decimal(inv_q["action_result"]["current_stock"]) == Decimal("10.000")

    # Scenario 4: Add stock
    add_q = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"business_id": biz_id, "message": "I purchased 20 new cotton sarees."},
    ).json()
    assert add_q["confirmation_pending"] is True
    add_conf = client.post(
        "/api/v1/voice/confirm",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_id": biz_id,
            "conversation_id": add_q["conversation_id"],
            "confirmation_id": add_q["confirmation_id"],
            "confirmed": True,
        },
    ).json()
    assert add_conf["action_executed"] is True
    assert Decimal(add_conf["action_result"]["new_stock"]) == Decimal("30.000")


# ---------------------------------------------------------------------------
# Scenario 5 & 6: Customer Payment & Profit Query
# ---------------------------------------------------------------------------


def test_scenario_5_6_customer_payment_and_profit_query(
    client: TestClient,
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = _create_product(
        client, token, biz_id, purchase_price="1000.00", selling_price="2000.00", stock="10.000"
    )
    cust = client.post(
        f"/api/v1/businesses/{biz_id}/customers/",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Ramesh", "phone": "+91 9876543211"},
    ).json()

    # Create unpaid sale for Ramesh (total 2000, balance 2000)
    client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
            "amount_paid": "0.00",
        },
    )

    # Scenario 5: "Ramesh paid ₹1,000."
    pay_chat = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"business_id": biz_id, "message": "Ramesh paid ₹1,000."},
    ).json()
    assert pay_chat["confirmation_pending"] is True
    pay_conf = client.post(
        "/api/v1/voice/confirm",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_id": biz_id,
            "conversation_id": pay_chat["conversation_id"],
            "confirmation_id": pay_chat["confirmation_id"],
            "confirmed": True,
        },
    ).json()
    assert pay_conf["action_executed"] is True
    assert Decimal(pay_conf["action_result"]["remaining_balance"]) == Decimal("1000.00")

    # Scenario 6: Profit query from report service (gross profit = 2000 - 1000 = 1000)
    profit_resp = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"business_id": biz_id, "message": "How much profit did I make this month?"},
    ).json()
    assert profit_resp["action_executed"] is True
    assert Decimal(profit_resp["action_result"]["gross_profit"]) == Decimal("1000.00")


# ---------------------------------------------------------------------------
# Scenario 7 & 8: Multilingual (Telugu/Hindi/English) & Corrections
# ---------------------------------------------------------------------------


def test_scenario_7_8_multilingual_and_corrections(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token, preferred_language="te")
    _create_product(client, token, biz_id)

    # Telugu input
    te_resp = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"business_id": biz_id, "message": "ఈ నెల లాభం ఎంత?"},
    ).json()
    assert te_resp["detected_language"] == "te"
    assert te_resp["response_language"] == "te"
    assert te_resp["action_executed"] is True

    # Hindi input with language update
    hi_resp = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"business_id": biz_id, "message": "बिजली पर 500 खर्च हुए", "language": "hi"},
    ).json()
    assert hi_resp["detected_language"] == "hi"
    assert hi_resp["confirmation_pending"] is True

    # Scenario 8: Correction ("I sold three cotton sarees" -> "Actually, two")
    s1 = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"business_id": biz_id, "message": "I sold three cotton sarees", "language": "en"},
    ).json()
    conv_id = s1["conversation_id"]
    client.put(
        f"/api/v1/voice/conversations/{conv_id}/language?business_id={biz_id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"preferred_language": "en"},
    )
    s2 = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"business_id": biz_id, "conversation_id": conv_id, "message": "Actually, only two."},
    ).json()
    assert s2["requires_clarification"] is True

    s3 = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"business_id": biz_id, "conversation_id": conv_id, "message": "paid in full"},
    ).json()
    assert s3["requires_clarification"] is True
    assert "selling price" in s3["assistant_response"]

    s4 = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"business_id": biz_id, "conversation_id": conv_id, "message": "2500"},
    ).json()
    assert s4["confirmation_pending"] is True
    assert Decimal(s4["pending_action_summary"]["quantity"]) == Decimal("2")
    assert Decimal(s4["pending_action_summary"]["amount_paid"]) == Decimal("5000.00")


@pytest.mark.parametrize(
    ("language", "message"),
    [
        (
            "en",
            "I sold three sarees for twenty-five hundred rupees each. "
            "The customer paid three thousand rupees.",
        ),
        (
            "hi",
            "मैंने तीन साड़ियाँ पच्चीस सौ रुपये प्रति साड़ी बेचीं। "
            "ग्राहक ने तीन हजार रुपये दिए।",
        ),
        (
            "te",
            "నేను మూడు చీరలను ఒక్కొక్కటి రెండువేల ఐదు వందల రూపాయలకు అమ్మాను. "
            "కస్టమర్ మూడు వేల రూపాయలు చెల్లించారు.",
        ),
    ],
)
def test_multilingual_saree_sale_values_require_confirmation(
    client: TestClient,
    db_session: Session,
    language: str,
    message: str,
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    product = _create_product(client, token, biz_id, name="Cotton Saree")

    response = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_id": biz_id,
            "message": message,
            "language": language,
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["recognized_intent"] == "create_sale"
    assert result["confirmation_pending"] is True
    summary = result["pending_action_summary"]
    assert summary["product_name"] == "Cotton Saree"
    assert Decimal(summary["quantity"]) == Decimal("3")
    assert Decimal(summary["unit_selling_price"]) == Decimal("2500")
    assert Decimal(summary["total_amount"]) == Decimal("7500")
    assert Decimal(summary["amount_paid"]) == Decimal("3000")
    assert Decimal(summary["balance_due"]) == Decimal("4500")
    assert len(db_session.execute(select(Sale)).scalars().all()) == 0
    assert Decimal(
        db_session.get(Product, product["id"]).current_stock
    ) == Decimal("10.000")
    assert result["stage_timings_ms"]["total_response_ms"] >= 0
    assert result["stage_timings_ms"]["business_product_matching_ms"] >= 0


# ---------------------------------------------------------------------------
# Scenario 9, 10, 11, 12: Confirmation Safety, Security, Failures, Audio Upload
# ---------------------------------------------------------------------------


def test_scenario_9_10_confirmation_safety_and_multi_tenant_security(
    client: TestClient, db_session: Session
) -> None:
    _, token_a = _create_user_and_login(client, email="va@example.com")
    _, token_b = _create_user_and_login(client, email="vb@example.com")
    biz_a = _create_business(client, token_a, name="Biz A")

    # Rejected confirmation never executes
    exp = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"business_id": biz_a, "message": "I spent 300 on rent"},
    ).json()
    conv_id = exp["conversation_id"]

    rej = client.post(
        "/api/v1/voice/confirm",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "business_id": biz_a,
            "conversation_id": conv_id,
            "confirmation_id": exp["confirmation_id"],
            "confirmed": False,
        },
    ).json()
    assert rej["action_executed"] is False
    assert len(db_session.execute(select(Expense)).scalars().all()) == 0

    # Expired confirmation rejected
    exp2 = client.post(
        "/api/v1/voice/chat",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"business_id": biz_a, "message": "I spent 400 on rent"},
    ).json()
    conv_obj = db_session.execute(
        select(VoiceConversation).where(
            VoiceConversation.session_uuid == exp2["conversation_id"]
        )
    ).scalar_one()
    conv_obj.pending_confirmation_expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.add(conv_obj)
    db_session.commit()

    expired_resp = client.post(
        "/api/v1/voice/confirm",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "business_id": biz_a,
            "conversation_id": exp2["conversation_id"],
            "confirmation_id": exp2["confirmation_id"],
            "confirmed": True,
        },
    )
    assert expired_resp.status_code == 400

    # User B cannot access User A's business or conversation
    assert (
        client.get(
            f"/api/v1/voice/conversations/{conv_id}?business_id={biz_a}",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/voice/chat",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"business_id": biz_a, "message": "How much profit did I make?"},
        ).status_code
        == 404
    )


def test_scenario_11_12_audio_upload_and_provider_failures(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    _create_product(client, token, biz_id)

    # Empty audio rejected
    empty_resp = client.post(
        "/api/v1/voice/process",
        headers={"Authorization": f"Bearer {token}"},
        data={"business_id": str(biz_id)},
        files={"audio": ("test.wav", b"", "audio/wav")},
    )
    assert empty_resp.status_code == 400

    # Unsupported audio format rejected
    bad_ext = client.post(
        "/api/v1/voice/process",
        headers={"Authorization": f"Bearer {token}"},
        data={"business_id": str(biz_id)},
        files={"audio": ("malware.exe", b"hello", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    transcription = client.post(
        "/api/v1/voice/transcribe",
        headers={"Authorization": f"Bearer {token}"},
        data={"business_id": str(biz_id), "language_hint": "hi"},
        files={"audio": ("query.webm", b"How many cotton sarees are available?", "audio/webm")},
    )
    assert transcription.status_code == 200
    assert transcription.json()["text"] == "How many cotton sarees are available?"
    assert transcription.json()["detected_language"] == "hi"
    assert "backend_total_ms" in transcription.json()["stage_timings_ms"]

    # Valid audio upload through MockASRProvider -> RuleBasedLLMProvider -> ReportService
    ok_audio = client.post(
        "/api/v1/voice/process",
        headers={"Authorization": f"Bearer {token}"},
        data={"business_id": str(biz_id)},
        files={"audio": ("query.wav", b"How many cotton sarees are available?", "audio/wav")},
    )
    assert ok_audio.status_code == 200
    assert ok_audio.json()["action_executed"] is True
    assert Decimal(ok_audio.json()["action_result"]["current_stock"]) == Decimal("10.000")

    # OpenAI provider missing API key & timeout handling
    no_key_settings = AISettings(
        asr_provider="openai",
        asr_model="whisper-1",
        llm_provider="openai",
        llm_model="gpt-4o-mini",
        tts_provider="none",
        tts_model="tts-1",
        tts_voice="alloy",
        api_key="",
        base_url="https://api.openai.com/v1",
        request_timeout_seconds=10,
        max_audio_size_bytes=1024 * 1024,
        supported_languages=("en", "hi", "te"),
        conversation_ttl_minutes=60,
        confirmation_ttl_minutes=10,
    )
    with pytest.raises(AIProviderError):
        OpenAIASRProvider(no_key_settings).transcribe(b"abc", "a.wav")
    with pytest.raises(AIProviderError):
        OpenAILLMProvider(no_key_settings).extract_intent("hi", "en", [], None, [])

    with_key_settings = AISettings(
        **{**no_key_settings.__dict__, "api_key": "sk-test-dummy"}
    )
    with patch("httpx.Client.post", side_effect= AIProviderTimeoutError("timeout")):
        with pytest.raises(AIProviderTimeoutError):
            OpenAILLMProvider(with_key_settings).extract_intent("hi", "en", [], None, [])


def test_faster_whisper_reuses_model_and_transcribes_from_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeWhisperModel:
        instances = 0
        received_audio: object | None = None
        received_options: dict[str, object] = {}

        def __init__(self, *args: object, **kwargs: object) -> None:
            type(self).instances += 1

        def transcribe(self, audio: object, **kwargs: object):
            type(self).received_audio = audio
            type(self).received_options = kwargs
            return iter([SimpleNamespace(text="sample transcript")]), SimpleNamespace(
                language="te", duration=1.25
            )

    import faster_whisper

    monkeypatch.setattr(faster_whisper, "WhisperModel", FakeWhisperModel)
    monkeypatch.setattr(local_providers, "_WHISPER_MODEL_CACHE", {})
    provider = FasterWhisperASRProvider(ai_settings)

    first = provider.transcribe(b"\x00fake-audio", "sample.wav", "audio/wav", "te")
    second = provider.transcribe(b"\x00fake-audio", "sample.wav", "audio/wav", "te")

    assert first.text == second.text == "sample transcript"
    assert FakeWhisperModel.instances == 1
    assert isinstance(FakeWhisperModel.received_audio, BytesIO)
    assert FakeWhisperModel.received_options["language"] == "te"
    assert FakeWhisperModel.received_options["beam_size"] == 5
    assert first.stage_timings_ms["whisper_model_loading_ms"] >= 0
    assert first.stage_timings_ms["speech_transcription_ms"] >= 0


def test_sale_selects_category_and_updates_only_that_inventory_record(
    client: TestClient, db_session: Session
) -> None:
    _, token = _create_user_and_login(client)
    business_id = _create_business(client, token)
    cotton = _create_product(
        client,
        token,
        business_id,
        name="Saree",
        sku="S-COT",
        category="Cotton",
        selling_price="1500.00",
        stock="10.000",
    )
    silk = _create_product(
        client,
        token,
        business_id,
        name="Saree",
        sku="S-SILK",
        category="Silk",
        stock="5.000",
    )
    designer = _create_product(
        client,
        token,
        business_id,
        name="Saree",
        sku="S-DES",
        category="Designer",
        stock="3.000",
    )

    start = _voice_chat(client, token, business_id, "I sold 2 sarees.")
    assert start.status_code == 200
    start_data = start.json()
    assert start_data["requires_clarification"] is True
    assert all(
        category in start_data["assistant_response"]
        for category in ("Cotton", "Silk", "Designer")
    )
    conversation_id = start_data["conversation_id"]
    assert Decimal(db_session.get(Product, cotton["id"]).current_stock) == Decimal("10")
    assert Decimal(db_session.get(Product, silk["id"]).current_stock) == Decimal("5")

    category = _voice_chat(
        client, token, business_id, "Cotton", conversation_id=conversation_id
    ).json()
    assert "10 Cotton Sarees available" in category["assistant_response"]
    assert "selling price" in category["assistant_response"]

    price = _voice_chat(
        client,
        token,
        business_id,
        "2500 rupees per saree",
        conversation_id=conversation_id,
    ).json()
    assert "How much did the customer pay?" in price["assistant_response"]

    payment = _voice_chat(
        client,
        token,
        business_id,
        "The customer paid 3000 rupees",
        conversation_id=conversation_id,
    ).json()
    assert payment["confirmation_pending"] is True
    summary = payment["pending_action_summary"]
    assert summary["product_name"] == "Saree"
    assert summary["product_category"] == "Cotton"
    assert Decimal(summary["quantity"]) == Decimal("2")
    assert Decimal(summary["unit_selling_price"]) == Decimal("2500")
    assert Decimal(summary["total_amount"]) == Decimal("5000.00")
    assert Decimal(summary["amount_paid"]) == Decimal("3000.00")
    conversation = db_session.execute(
        select(VoiceConversation).where(
            VoiceConversation.session_uuid == conversation_id
        )
    ).scalar_one()
    assert conversation.pending_state["tool_args"]["product_id"] == cotton["id"]

    # No stock changes until the explicit confirmation.
    assert Decimal(db_session.get(Product, cotton["id"]).current_stock) == Decimal("10")
    confirmation_id = payment["confirmation_id"]
    confirmed = _confirm_voice_action(
        client,
        token,
        business_id,
        conversation_id,
        confirmation_id,
        "stable-sale-confirmation",
    )
    assert confirmed.status_code == 200
    action_result = confirmed.json()["action_result"]
    assert action_result["product_category"] == "Cotton"
    assert Decimal(action_result["remaining_stock"]) == Decimal("8")

    retry = _confirm_voice_action(
        client,
        token,
        business_id,
        conversation_id,
        confirmation_id,
        "stable-sale-confirmation",
    )
    assert retry.status_code == 200
    assert len(db_session.execute(select(Sale)).scalars().all()) == 1
    assert Decimal(db_session.get(Product, cotton["id"]).current_stock) == Decimal("8")
    assert Decimal(db_session.get(Product, silk["id"]).current_stock) == Decimal("5")
    assert Decimal(db_session.get(Product, designer["id"]).current_stock) == Decimal("3")
    assert Decimal(db_session.get(Product, cotton["id"]).selling_price) == Decimal("1500")
    sale_item = db_session.execute(select(SaleItem)).scalar_one()
    assert sale_item.product_id == cotton["id"]
    assert Decimal(sale_item.unit_price) == Decimal("2500.00")


def test_voice_rejects_unavailable_category_and_product(
    client: TestClient, db_session: Session
) -> None:
    _, token = _create_user_and_login(client)
    business_id = _create_business(client, token)
    _create_product(
        client, token, business_id, name="Saree", sku="S-COT", category="Cotton"
    )
    _create_product(
        client, token, business_id, name="Saree", sku="S-SILK", category="Silk"
    )

    started = _voice_chat(client, token, business_id, "I sold 2 sarees.").json()
    invalid_category = _voice_chat(
        client,
        token,
        business_id,
        "Banarasi",
        conversation_id=started["conversation_id"],
    ).json()
    assert "Banarasi saree is not available in your inventory" in invalid_category[
        "assistant_response"
    ]
    assert "Cotton" in invalid_category["assistant_response"]
    assert len(db_session.execute(select(Sale)).scalars().all()) == 0

    missing_product = _voice_chat(
        client,
        token,
        business_id,
        "I sold 1 kurta at 100 each and the customer paid 100.",
    ).json()
    assert "could not find" in missing_product["assistant_response"]
    assert len(db_session.execute(select(Sale)).scalars().all()) == 0


def test_duplicate_name_and_category_requires_a_distinguishing_detail(
    client: TestClient, db_session: Session
) -> None:
    _, token = _create_user_and_login(client)
    business_id = _create_business(client, token)
    red = _create_product(
        client,
        token,
        business_id,
        name="Blouse",
        sku="BL-RED",
        category="Cotton",
        description="Red border",
        stock="5.000",
    )
    blue = _create_product(
        client,
        token,
        business_id,
        name="Blouse",
        sku="BL-BLUE",
        category="Cotton",
        description="Blue border",
        stock="4.000",
    )

    started = _voice_chat(
        client,
        token,
        business_id,
        "I sold 1 cotton blouse at 800 each and the customer paid 800.",
    ).json()
    assert started["requires_clarification"] is True
    assert "BL-RED" in started["assistant_response"]
    assert "BL-BLUE" in started["assistant_response"]

    selected = _voice_chat(
        client,
        token,
        business_id,
        "BL-BLUE",
        conversation_id=started["conversation_id"],
    ).json()
    assert selected["confirmation_pending"] is True
    assert selected["pending_action_summary"]["product_category"] == "Cotton"
    confirmed = _confirm_voice_action(
        client,
        token,
        business_id,
        started["conversation_id"],
        selected["confirmation_id"],
        "blue-blouse-sale",
    )
    assert confirmed.status_code == 200
    assert Decimal(db_session.get(Product, blue["id"]).current_stock) == Decimal("3")
    assert Decimal(db_session.get(Product, red["id"]).current_stock) == Decimal("5")


def test_voice_rejects_overselling_and_accepts_suggested_quantity(
    client: TestClient, db_session: Session
) -> None:
    _, token = _create_user_and_login(client)
    business_id = _create_business(client, token)
    product = _create_product(
        client,
        token,
        business_id,
        name="Saree",
        sku="S-COT",
        category="Cotton",
        stock="5.000",
    )

    shortage = _voice_chat(
        client,
        token,
        business_id,
        "I sold 8 cotton sarees at 250 each and the customer paid 1000.",
    ).json()
    assert "only have 5" in shortage["assistant_response"]
    assert "Would you like to sell 5 instead" in shortage["assistant_response"]
    assert len(db_session.execute(select(Sale)).scalars().all()) == 0
    assert Decimal(db_session.get(Product, product["id"]).current_stock) == Decimal("5")

    accepted = _voice_chat(
        client,
        token,
        business_id,
        "yes",
        conversation_id=shortage["conversation_id"],
    ).json()
    assert accepted["confirmation_pending"] is True
    assert Decimal(accepted["pending_action_summary"]["quantity"]) == Decimal("5")
    confirmed = _confirm_voice_action(
        client,
        token,
        business_id,
        shortage["conversation_id"],
        accepted["confirmation_id"],
        "limited-stock-sale",
    )
    assert confirmed.status_code == 200
    assert Decimal(db_session.get(Product, product["id"]).current_stock) == Decimal("0")


@pytest.mark.parametrize(
    ("language", "message", "price_question"),
    [
        ("hi", "मैंने दो सूती साड़ियाँ बेचीं", "प्रति यूनिट बिक्री मूल्य"),
        ("te", "నేను రెండు పత్తి చీరలు అమ్మాను", "ఒక్కో యూనిట్ అమ్మకపు ధర"),
    ],
)
def test_voice_matches_category_in_hindi_and_telugu(
    client: TestClient,
    db_session: Session,
    language: str,
    message: str,
    price_question: str,
) -> None:
    _, token = _create_user_and_login(client)
    business_id = _create_business(client, token)
    product = _create_product(
        client,
        token,
        business_id,
        name="Saree",
        sku=f"S-{language}",
        category="Cotton",
    )

    response = _voice_chat(
        client, token, business_id, message, language=language
    ).json()
    assert response["recognized_intent"] == "create_sale"
    assert response["requires_clarification"] is True
    assert price_question in response["assistant_response"]
    assert "10" in response["assistant_response"]
    assert len(db_session.execute(select(Sale)).scalars().all()) == 0
    assert Decimal(db_session.get(Product, product["id"]).current_stock) == Decimal("10")


def test_text_and_audio_sales_are_scoped_to_the_active_business_inventory(
    client: TestClient, db_session: Session
) -> None:
    _, token = _create_user_and_login(client)
    business_a = _create_business(client, token, name="Business A")
    business_b = _create_business(client, token, name="Business B")
    product_a = _create_product(
        client,
        token,
        business_a,
        name="Saree",
        sku="A-COT",
        category="Cotton",
        stock="5.000",
    )
    product_b = _create_product(
        client,
        token,
        business_b,
        name="Saree",
        sku="B-COT",
        category="Cotton",
        stock="7.000",
    )
    message = (
        "I sold 1 cotton saree at 2500 each and the customer paid the full amount."
    )

    text_sale = _voice_chat(client, token, business_a, message).json()
    assert text_sale["confirmation_pending"] is True
    confirmed_text = _confirm_voice_action(
        client,
        token,
        business_a,
        text_sale["conversation_id"],
        text_sale["confirmation_id"],
        "business-a-sale",
    )
    assert confirmed_text.status_code == 200
    assert Decimal(db_session.get(Product, product_a["id"]).current_stock) == Decimal("4")
    assert Decimal(db_session.get(Product, product_b["id"]).current_stock) == Decimal("7")

    audio_sale = client.post(
        "/api/v1/voice/process",
        headers={"Authorization": f"Bearer {token}"},
        data={"business_id": str(business_b), "language_hint": "en"},
        files={"audio": ("sale.wav", message.encode(), "audio/wav")},
    )
    assert audio_sale.status_code == 200
    audio_data = audio_sale.json()
    assert audio_data["confirmation_pending"] is True
    assert Decimal(db_session.get(Product, product_b["id"]).current_stock) == Decimal("7")
    confirmed_audio = _confirm_voice_action(
        client,
        token,
        business_b,
        audio_data["conversation_id"],
        audio_data["confirmation_id"],
        "business-b-audio-sale",
    )
    assert confirmed_audio.status_code == 200
    assert Decimal(db_session.get(Product, product_a["id"]).current_stock) == Decimal("4")
    assert Decimal(db_session.get(Product, product_b["id"]).current_stock) == Decimal("6")
    assert len(db_session.execute(select(Sale)).scalars().all()) == 2
