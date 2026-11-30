"""Automated tests for Business Onboarding and Management (Milestone 2)."""
from __future__ import annotations

import os
import sys
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.database.connection import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.business import Business  # noqa: E402
from app.models.business_member import BusinessMember  # noqa: E402
from app.models.user import User  # noqa: E402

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

TABLES = [User.__table__, Business.__table__, BusinessMember.__table__]


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create isolated in-memory users, businesses, and business_members tables."""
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
    name: str = "Lakshmi Devi",
    email: str = "lakshmi@example.com",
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
    data = login.json()
    return data["user_id"], data["access_token"]


def _sample_business_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "business_name": "Lakshmi Silk Sarees",
        "business_type": "Saree shop",
        "description": "Handloom Pochampally and Banarasi sarees",
        "phone": "+91 9876543210",
        "email": "shop@lakshmisarees.in",
        "address": "12-4-56 Main Bazaar",
        "city": "Hyderabad",
        "state": "Telangana",
        "pincode": "500001",
    }
    payload.update(overrides)
    return payload


def test_create_business_authenticated(client: TestClient) -> None:
    user_id, token = _create_user_and_login(client)
    resp = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token}"},
        json=_sample_business_payload(),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["business_name"] == "Lakshmi Silk Sarees"
    assert data["business_type"] == "Saree shop"
    assert data["contact_name"] == "Lakshmi Devi"
    assert data["preferred_language"] == "en"
    assert data["currency"] == "INR"
    assert data["is_active"] is True
    assert data["owner_id"] == user_id


def test_create_business_unauthenticated(client: TestClient) -> None:
    resp = client.post("/api/v1/businesses/", json=_sample_business_payload())
    assert resp.status_code == 401


def test_business_membership_created_on_create(
    client: TestClient, db_session: Session
) -> None:
    user_id, token = _create_user_and_login(client)
    resp = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token}"},
        json=_sample_business_payload(business_type="Boutique"),
    )
    assert resp.status_code == 201
    business_id = resp.json()["id"]

    membership = db_session.execute(
        select(BusinessMember).where(
            BusinessMember.user_id == user_id,
            BusinessMember.business_id == business_id,
        )
    ).scalar_one_or_none()
    assert membership is not None
    assert membership.role == "owner"


def test_get_my_businesses_returns_only_own(client: TestClient) -> None:
    _, token_a = _create_user_and_login(
        client, name="User A", email="usera@example.com"
    )
    _, token_b = _create_user_and_login(
        client, name="User B", email="userb@example.com"
    )

    resp_a = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token_a}"},
        json=_sample_business_payload(business_name="A Handicrafts", business_type="Handicrafts"),
    )
    assert resp_a.status_code == 201

    resp_b = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token_b}"},
        json=_sample_business_payload(business_name="B Jewellers", business_type="Jewellery shop"),
    )
    assert resp_b.status_code == 201

    list_a = client.get(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert list_a.status_code == 200
    items_a = list_a.json()
    assert len(items_a) == 1
    assert items_a[0]["business_name"] == "A Handicrafts"


def test_cannot_retrieve_another_users_business(client: TestClient) -> None:
    _, token_a = _create_user_and_login(
        client, name="User A", email="a2@example.com"
    )
    _, token_b = _create_user_and_login(
        client, name="User B", email="b2@example.com"
    )

    created = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token_a}"},
        json=_sample_business_payload(),
    )
    business_id = created.json()["id"]

    resp = client.get(
        f"/api/v1/businesses/{business_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert resp.status_code == 404


def test_update_own_business_and_reject_owner_change(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    created = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token}"},
        json=_sample_business_payload(business_type="Tailoring business"),
    )
    business_id = created.json()["id"]

    updated = client.put(
        f"/api/v1/businesses/{business_id}",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_name": "Lakshmi Designer Boutique",
            "city": "Vijayawada",
            "preferred_language": "te",
        },
    )
    assert updated.status_code == 200
    data = updated.json()
    assert data["business_name"] == "Lakshmi Designer Boutique"
    assert data["city"] == "Vijayawada"
    assert data["preferred_language"] == "te"

    owner_change = client.put(
        f"/api/v1/businesses/{business_id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"owner_id": 999},
    )
    assert owner_change.status_code == 422


def test_unauthorized_user_cannot_update_business(
    client: TestClient, db_session: Session
) -> None:
    _, token_owner = _create_user_and_login(
        client, name="Owner", email="owner3@example.com"
    )
    staff_id, token_staff = _create_user_and_login(
        client, name="Staff", email="staff3@example.com"
    )
    _, token_outsider = _create_user_and_login(
        client, name="Outsider", email="outsider3@example.com"
    )

    created = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token_owner}"},
        json=_sample_business_payload(),
    )
    business_id = created.json()["id"]

    # Non-member cannot access or update
    outsider_resp = client.put(
        f"/api/v1/businesses/{business_id}",
        headers={"Authorization": f"Bearer {token_outsider}"},
        json={"business_name": "Hacked Name"},
    )
    assert outsider_resp.status_code == 404

    # Basic 'staff' member cannot update business details
    db_session.add(
        BusinessMember(user_id=staff_id, business_id=business_id, role="staff")
    )
    db_session.commit()

    staff_resp = client.put(
        f"/api/v1/businesses/{business_id}",
        headers={"Authorization": f"Bearer {token_staff}"},
        json={"business_name": "Staff Edit"},
    )
    assert staff_resp.status_code == 403


def test_deactivate_business_owner_only(
    client: TestClient, db_session: Session
) -> None:
    _, token_owner = _create_user_and_login(
        client, name="Owner", email="owner4@example.com"
    )
    manager_id, token_manager = _create_user_and_login(
        client, name="Manager", email="manager4@example.com"
    )
    _, token_outsider = _create_user_and_login(
        client, name="Outsider", email="outsider4@example.com"
    )

    created = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token_owner}"},
        json=_sample_business_payload(business_type="Home-based food"),
    )
    business_id = created.json()["id"]

    # Outsider cannot deactivate
    assert (
        client.delete(
            f"/api/v1/businesses/{business_id}",
            headers={"Authorization": f"Bearer {token_outsider}"},
        ).status_code
        == 404
    )

    # Non-owner manager cannot deactivate
    db_session.add(
        BusinessMember(user_id=manager_id, business_id=business_id, role="manager")
    )
    db_session.commit()
    assert (
        client.delete(
            f"/api/v1/businesses/{business_id}",
            headers={"Authorization": f"Bearer {token_manager}"},
        ).status_code
        == 403
    )

    # Owner safely deactivates business
    deact = client.delete(
        f"/api/v1/businesses/{business_id}",
        headers={"Authorization": f"Bearer {token_owner}"},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False


@pytest.mark.parametrize("lang", ["en", "hi", "te"])
def test_preferred_language_valid_values(client: TestClient, lang: str) -> None:
    _, token = _create_user_and_login(
        client, email=f"lang_{lang}@example.com"
    )
    resp = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token}"},
        json=_sample_business_payload(preferred_language=lang),
    )
    assert resp.status_code == 201
    assert resp.json()["preferred_language"] == lang


def test_preferred_language_invalid_rejected(client: TestClient) -> None:
    _, token = _create_user_and_login(client, email="lang_bad@example.com")
    resp = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token}"},
        json=_sample_business_payload(preferred_language="fr"),
    )
    assert resp.status_code == 422


def test_multiple_businesses_per_user(client: TestClient) -> None:
    _, token = _create_user_and_login(client, email="multi@example.com")

    first = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token}"},
        json=_sample_business_payload(
            business_name="Multi Retail Store",
            business_type="Retail store",
        ),
    )
    second = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token}"},
        json=_sample_business_payload(
            business_name="Multi Pickles & Snacks",
            business_type="Home-based food",
            preferred_language="hi",
        ),
    )
    assert first.status_code == 201
    assert second.status_code == 201

    listing = client.get(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert listing.status_code == 200
    names = {item["business_name"] for item in listing.json()}
    assert names == {"Multi Retail Store", "Multi Pickles & Snacks"}
