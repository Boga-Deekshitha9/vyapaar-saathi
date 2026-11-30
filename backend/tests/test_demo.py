from __future__ import annotations

import os
import sys
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import app.models  # noqa: E402,F401
from app.database.connection import Base, get_db  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402


test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    fastapi_app.dependency_overrides[get_db] = override_get_db
    with TestClient(fastapi_app) as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()


def _demo_session(client: TestClient) -> tuple[str, int]:
    response = client.post("/api/v1/auth/demo")
    assert response.status_code == 201
    data = response.json()
    assert "password" not in data["user"]
    assert "password_hash" not in data["user"]
    businesses = client.get(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert businesses.status_code == 200
    return data["access_token"], businesses.json()[0]["id"]


def test_demo_session_is_seeded_and_scoped_per_judge(client: TestClient) -> None:
    first_token, first_business_id = _demo_session(client)
    second_token, second_business_id = _demo_session(client)
    first_headers = {"Authorization": f"Bearer {first_token}"}
    second_headers = {"Authorization": f"Bearer {second_token}"}

    assert first_business_id != second_business_id

    products = client.get(
        f"/api/v1/businesses/{first_business_id}/products/",
        headers=first_headers,
    )
    assert products.status_code == 200
    product_items = products.json()["items"]
    assert len(product_items) == 4
    cotton = next(
        item for item in product_items
        if item["product_name"] == "Mangalgiri Cotton Saree"
    )
    assert float(cotton["current_stock"]) == 9

    sales = client.get(
        f"/api/v1/businesses/{first_business_id}/sales/",
        headers=first_headers,
    )
    assert sales.status_code == 200
    assert len(sales.json()["items"]) == 4
    assert {sale["payment_status"] for sale in sales.json()["items"]} == {
        "paid",
        "partially_paid",
        "unpaid",
    }

    expenses = client.get(
        f"/api/v1/businesses/{first_business_id}/expenses/",
        headers=first_headers,
    )
    assert expenses.status_code == 200
    assert expenses.json()["total"] == 5

    customers = client.get(
        f"/api/v1/businesses/{first_business_id}/customers/",
        headers=first_headers,
    )
    assert customers.status_code == 200
    assert customers.json()["total"] == 3

    denied = client.get(
        f"/api/v1/businesses/{first_business_id}/products/",
        headers=second_headers,
    )
    assert denied.status_code == 404


def test_demo_endpoint_does_not_replace_registered_user_ownership(
    client: TestClient,
) -> None:
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Registered Shopkeeper",
            "email": "registered@example.com",
            "password": "Shopkeeper123",
        },
    )
    assert registration.status_code == 201
    demo_token, demo_business_id = _demo_session(client)
    real_login = client.post(
        "/api/v1/auth/login",
        json={"email": "registered@example.com", "password": "Shopkeeper123"},
    )
    assert real_login.status_code == 200

    response = client.get(
        f"/api/v1/businesses/{demo_business_id}/products/",
        headers={"Authorization": f"Bearer {real_login.json()['access_token']}"},
    )
    assert response.status_code == 404
    assert demo_token


@pytest.mark.parametrize(
    ("message", "expected_text"),
    [
        ("Show my sales today.", "₹7100.00"),
        ("How much did I sell this month?", "₹14200.00"),
        ("Show my low-stock products.", "Embroidered Maggam Blouse Piece"),
        ("How many products do I have?", "4 active products"),
        ("What is the price of cotton sarees?", "₹1850.00"),
        ("How much payment is pending?", "₹10350.00"),
        ("Show my expenses.", "₹15570.00"),
        ("Who are my customers?", "Sunitha Rao"),
    ],
)
def test_demo_voice_queries_answer_from_seeded_records(
    client: TestClient, message: str, expected_text: str
) -> None:
    token, business_id = _demo_session(client)
    response = client.post(
        "/api/v1/voice/chat",
        json={"business_id": business_id, "message": message},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert expected_text in response.json()["assistant_response"]
