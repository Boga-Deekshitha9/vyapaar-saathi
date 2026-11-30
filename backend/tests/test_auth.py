"""Automated tests for Authentication and User Management (Milestone 1)."""
from __future__ import annotations

import os
import sys
from collections.abc import Generator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.core.security import create_access_token  # noqa: E402
from app.database.connection import get_db  # noqa: E402
from app.main import app  # noqa: E402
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


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create an isolated in-memory users table for each test."""
    User.__table__.create(bind=test_engine, checkfirst=True)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        User.__table__.drop(bind=test_engine, checkfirst=True)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to the isolated test database session."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _register_sample_user(
    client: TestClient,
    name: str = "Ramesh Kumar",
    email: str = "ramesh@example.com",
    password: str = "Vyapaar123",
    phone: str | None = "+91 9876543210",
):
    payload: dict[str, object] = {
        "name": name,
        "email": email,
        "password": password,
    }
    if phone is not None:
        payload["phone"] = phone
    return client.post("/api/v1/auth/register", json=payload)


def _login_sample_user(
    client: TestClient,
    email: str = "ramesh@example.com",
    password: str = "Vyapaar123",
):
    return client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )


def test_register_success(client: TestClient) -> None:
    response = _register_sample_user(client)
    assert response.status_code == 201
    data = response.json()
    assert data["full_name"] == "Ramesh Kumar"
    assert data["email"] == "ramesh@example.com"
    assert data["phone"] == "+91 9876543210"
    assert data["is_active"] is True
    assert "id" in data
    assert "created_at" in data
    assert "password" not in data
    assert "password_hash" not in data


def test_register_duplicate_email(client: TestClient) -> None:
    first = _register_sample_user(client, email="dup@example.com")
    assert first.status_code == 201

    second = _register_sample_user(client, email="DUP@example.com")
    assert second.status_code == 409
    assert second.json()["detail"] == "Email is already registered"


def test_register_invalid_email(client: TestClient) -> None:
    response = _register_sample_user(client, email="not-an-email")
    assert response.status_code == 422


@pytest.mark.parametrize(
    "weak_password",
    [
        "short1",       # fewer than 8 chars
        "allletters",   # missing digit
        "12345678",     # missing letter
        "        ",     # whitespace only
    ],
)
def test_register_weak_password(client: TestClient, weak_password: str) -> None:
    response = _register_sample_user(client, password=weak_password)
    assert response.status_code == 422


def test_login_success(client: TestClient) -> None:
    reg_resp = _register_sample_user(client)
    assert reg_resp.status_code == 201

    login_resp = _login_sample_user(client)
    assert login_resp.status_code == 200
    data = login_resp.json()
    assert data["token_type"] == "bearer"
    assert isinstance(data["access_token"], str) and len(data["access_token"]) > 20
    assert data["expires_in"] > 0
    assert data["user_id"] == reg_resp.json()["id"]
    assert data["user"]["email"] == "ramesh@example.com"
    assert "password_hash" not in data["user"]


def test_login_incorrect_password(client: TestClient) -> None:
    assert _register_sample_user(client).status_code == 201

    response = _login_sample_user(client, password="WrongPassword1")
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_me_without_token(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_me_with_invalid_token(client: TestClient) -> None:
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert response.status_code == 401


def test_me_with_expired_token(client: TestClient) -> None:
    reg_resp = _register_sample_user(client)
    assert reg_resp.status_code == 201
    user_id = reg_resp.json()["id"]

    expired_token, _ = create_access_token(
        subject=user_id,
        expires_delta=timedelta(seconds=-10),
    )
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401


def test_me_with_valid_token(client: TestClient) -> None:
    assert _register_sample_user(client).status_code == 201
    token = _login_sample_user(client).json()["access_token"]

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "ramesh@example.com"
    assert data["full_name"] == "Ramesh Kumar"
    assert "password_hash" not in data


def test_update_profile_success(client: TestClient) -> None:
    assert _register_sample_user(client).status_code == 201
    token = _login_sample_user(client).json()["access_token"]

    response = client.put(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Ramesh Sharma", "phone": "+91 9988776655"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["full_name"] == "Ramesh Sharma"
    assert data["phone"] == "+91 9988776655"
    assert data["email"] == "ramesh@example.com"


def test_update_profile_rejects_email_change(client: TestClient) -> None:
    assert _register_sample_user(client).status_code == 201
    token = _login_sample_user(client).json()["access_token"]

    response = client.put(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"email": "new@example.com"},
    )
    assert response.status_code == 422


def test_update_profile_without_authentication(client: TestClient) -> None:
    response = client.put(
        "/api/v1/users/me",
        json={"name": "Unauthorized User"},
    )
    assert response.status_code == 401


def test_logout_stateless(client: TestClient) -> None:
    unauth = client.post("/api/v1/auth/logout")
    assert unauth.status_code == 401

    assert _register_sample_user(client).status_code == 201
    token = _login_sample_user(client).json()["access_token"]

    auth_resp = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert auth_resp.status_code == 200
    assert auth_resp.json()["strategy"] == "stateless_token_expiry"
