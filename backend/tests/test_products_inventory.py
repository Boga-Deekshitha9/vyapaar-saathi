"""Automated tests for Product and Inventory Management (Milestone 3)."""
from __future__ import annotations

import os
import sys
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi import HTTPException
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
from app.models.product import Product  # noqa: E402
from app.models.stock_movement import StockMovement  # noqa: E402
from app.models.user import User  # noqa: E402
from app.schemas.stock_movement import StockOutRequest  # noqa: E402
from app.services.inventory_service import remove_stock  # noqa: E402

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
    Product.__table__,
    StockMovement.__table__,
]


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create isolated in-memory tables for product & inventory tests."""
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
    name: str = "Ananya Rao",
    email: str = "ananya@example.com",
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


def _create_business(
    client: TestClient,
    token: str,
    name: str = "Ananya Boutique",
    business_type: str = "Boutique",
) -> int:
    resp = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_name": name,
            "business_type": business_type,
            "phone": "+91 9876543210",
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def _product_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "product_name": "Kanchipuram Silk Saree",
        "description": "Pure mulberry silk with zari border",
        "category": "Sarees",
        "sku": "SAREE-001",
        "unit": "piece",
        "purchase_price": "4500.00",
        "selling_price": "6200.00",
        "current_stock": "10.000",
        "low_stock_threshold": "3.000",
    }
    payload.update(overrides)
    return payload


# ---------------------------------------------------------------------------
# Product Tests (1 - 13)
# ---------------------------------------------------------------------------


def test_create_product_success(client: TestClient, db_session: Session) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)

    resp = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(unit="meter"),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["business_id"] == biz_id
    assert data["product_name"] == "Kanchipuram Silk Saree"
    assert data["unit"] == "meter"
    assert Decimal(data["purchase_price"]) == Decimal("4500.00")
    assert Decimal(data["selling_price"]) == Decimal("6200.00")
    assert Decimal(data["current_stock"]) == Decimal("10.000")
    assert data["is_active"] is True

    movements = db_session.execute(
        select(StockMovement).where(StockMovement.product_id == data["id"])
    ).scalars().all()
    assert len(movements) == 1
    assert movements[0].movement_type == "IN"
    assert Decimal(movements[0].quantity) == Decimal("10.000")


def test_create_product_unauthenticated(client: TestClient) -> None:
    resp = client.post("/api/v1/businesses/1/products/", json=_product_payload())
    assert resp.status_code == 401


def test_create_product_non_member_rejected(client: TestClient) -> None:
    _, token_owner = _create_user_and_login(client, email="owner1@example.com")
    _, token_other = _create_user_and_login(client, email="other1@example.com")
    biz_id = _create_business(client, token_owner)

    resp = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token_other}"},
        json=_product_payload(),
    )
    assert resp.status_code == 404


def test_reject_negative_selling_price(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)

    resp = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(selling_price="-10.00"),
    )
    assert resp.status_code == 422


def test_reject_negative_purchase_price(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)

    resp = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(purchase_price="-1.00"),
    )
    assert resp.status_code == 422


def test_reject_negative_initial_stock(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)

    resp = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(current_stock="-5.000"),
    )
    assert resp.status_code == 422


def test_prevent_duplicate_sku_within_business(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)

    first = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(sku="DUP-SKU"),
    )
    assert first.status_code == 201

    second = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(product_name="Another Saree", sku="DUP-SKU"),
    )
    assert second.status_code == 409


def test_allow_same_sku_in_different_businesses(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_1 = _create_business(client, token, name="Shop One")
    biz_2 = _create_business(client, token, name="Shop Two")

    r1 = client.post(
        f"/api/v1/businesses/{biz_1}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(sku="SHARED-01"),
    )
    r2 = client.post(
        f"/api/v1/businesses/{biz_2}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(sku="SHARED-01"),
    )
    assert r1.status_code == 201
    assert r2.status_code == 201


def test_list_products_for_business_with_filters(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_1 = _create_business(client, token, name="Store 1")
    biz_2 = _create_business(client, token, name="Store 2")

    client.post(
        f"/api/v1/businesses/{biz_1}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(
            product_name="Mango Pickle",
            category="Food",
            sku="FOOD-1",
            unit="kg",
        ),
    )
    client.post(
        f"/api/v1/businesses/{biz_1}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(
            product_name="Silver Bangles",
            category="Jewellery",
            sku="JEW-1",
            unit="set",
        ),
    )
    client.post(
        f"/api/v1/businesses/{biz_2}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(product_name="Other Store Item", sku="OTH-1"),
    )

    all_biz1 = client.get(
        f"/api/v1/businesses/{biz_1}/products/",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert all_biz1.status_code == 200
    assert all_biz1.json()["total"] == 2

    search_resp = client.get(
        f"/api/v1/businesses/{biz_1}/products/?search=JEW-1",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert search_resp.json()["total"] == 1
    assert search_resp.json()["items"][0]["product_name"] == "Silver Bangles"

    cat_resp = client.get(
        f"/api/v1/businesses/{biz_1}/products/?category=food",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert cat_resp.json()["total"] == 1
    assert cat_resp.json()["items"][0]["product_name"] == "Mango Pickle"


def test_prevent_cross_business_product_access(client: TestClient) -> None:
    _, token_a = _create_user_and_login(client, email="a_prod@example.com")
    _, token_b = _create_user_and_login(client, email="b_prod@example.com")
    biz_a = _create_business(client, token_a, name="Biz A")
    biz_b = _create_business(client, token_b, name="Biz B")

    prod_a = client.post(
        f"/api/v1/businesses/{biz_a}/products/",
        headers={"Authorization": f"Bearer {token_a}"},
        json=_product_payload(),
    ).json()

    # User B cannot access User A's business product
    assert (
        client.get(
            f"/api/v1/businesses/{biz_a}/products/{prod_a['id']}",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )
    # User B cannot access prod_a via biz_b's URL either
    assert (
        client.get(
            f"/api/v1/businesses/{biz_b}/products/{prod_a['id']}",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )


def test_update_product_success_and_blocks_stock_or_business_change(
    client: TestClient,
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(),
    ).json()

    updated = client.put(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}",
        headers={"Authorization": f"Bearer {token}"},
        json={"product_name": "Updated Silk Saree", "selling_price": "6500.00"},
    )
    assert updated.status_code == 200
    assert updated.json()["product_name"] == "Updated Silk Saree"
    assert Decimal(updated.json()["selling_price"]) == Decimal("6500.00")

    # Direct stock mutation via general update is blocked
    assert (
        client.put(
            f"/api/v1/businesses/{biz_id}/products/{prod['id']}",
            headers={"Authorization": f"Bearer {token}"},
            json={"current_stock": "999.000"},
        ).status_code
        == 422
    )
    # Changing business_id is blocked
    assert (
        client.put(
            f"/api/v1/businesses/{biz_id}/products/{prod['id']}",
            headers={"Authorization": f"Bearer {token}"},
            json={"business_id": 999},
        ).status_code
        == 422
    )


def test_prevent_unauthorized_product_updates(
    client: TestClient, db_session: Session
) -> None:
    _, token_owner = _create_user_and_login(client, email="p_owner@example.com")
    staff_id, token_staff = _create_user_and_login(client, email="p_staff@example.com")
    biz_id = _create_business(client, token_owner)
    prod = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token_owner}"},
        json=_product_payload(),
    ).json()

    db_session.add(
        BusinessMember(user_id=staff_id, business_id=biz_id, role="staff")
    )
    db_session.commit()

    resp = client.put(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}",
        headers={"Authorization": f"Bearer {token_staff}"},
        json={"product_name": "Unauthorized Edit"},
    )
    assert resp.status_code == 403


def test_deactivate_product_preserves_history(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(current_stock="5.000"),
    ).json()

    deact = client.delete(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    # Stock movement history is preserved
    hist = client.get(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}/stock/movements",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert hist.status_code == 200
    assert hist.json()["total"] == 1

    # Inactive product rejects normal stock operations
    stock_in_resp = client.post(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}/stock/in",
        headers={"Authorization": f"Bearer {token}"},
        json={"quantity": "2.000"},
    )
    assert stock_in_resp.status_code == 400


# ---------------------------------------------------------------------------
# Inventory Tests (14 - 24)
# ---------------------------------------------------------------------------


def test_add_stock_success(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(current_stock="5.000"),
    ).json()

    resp = client.post(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}/stock/in",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "quantity": "15.500",
            "reason": "Supplier restock",
            "reference_number": "INV-2026-01",
            "notes": "Received from Surat supplier",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert Decimal(data["product"]["current_stock"]) == Decimal("20.500")
    assert data["movement"]["movement_type"] == "IN"
    assert Decimal(data["movement"]["previous_quantity"]) == Decimal("5.000")
    assert Decimal(data["movement"]["new_quantity"]) == Decimal("20.500")
    assert data["movement"]["reference_number"] == "INV-2026-01"


def test_remove_stock_success(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(current_stock="10.000"),
    ).json()

    resp = client.post(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}/stock/out",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "quantity": "4.000",
            "reason": "Damaged pieces",
            "reference_number": "DMG-01",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert Decimal(data["product"]["current_stock"]) == Decimal("6.000")
    assert data["movement"]["movement_type"] == "OUT"
    assert Decimal(data["movement"]["previous_quantity"]) == Decimal("10.000")
    assert Decimal(data["movement"]["new_quantity"]) == Decimal("6.000")


def test_reject_stock_out_greater_than_available(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(current_stock="3.000"),
    ).json()

    resp = client.post(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}/stock/out",
        headers={"Authorization": f"Bearer {token}"},
        json={"quantity": "5.000", "reason": "Manual dispatch"},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "Insufficient stock available"


@pytest.mark.parametrize("bad_qty", ["0", "-2.5"])
def test_reject_zero_or_negative_movement_quantities(
    client: TestClient, bad_qty: str
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(current_stock="10.000"),
    ).json()

    assert (
        client.post(
            f"/api/v1/businesses/{biz_id}/products/{prod['id']}/stock/in",
            headers={"Authorization": f"Bearer {token}"},
            json={"quantity": bad_qty},
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/businesses/{biz_id}/products/{prod['id']}/stock/out",
            headers={"Authorization": f"Bearer {token}"},
            json={"quantity": bad_qty, "reason": "Test"},
        ).status_code
        == 422
    )


def test_adjust_stock_success(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(current_stock="10.000"),
    ).json()

    resp = client.post(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}/stock/adjust",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "adjusted_quantity": "7.000",
            "reason": "Physical stock audit recount",
            "reference_number": "AUD-2026",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert Decimal(data["product"]["current_stock"]) == Decimal("7.000")
    assert data["movement"]["movement_type"] == "ADJUSTMENT"
    assert Decimal(data["movement"]["previous_quantity"]) == Decimal("10.000")
    assert Decimal(data["movement"]["new_quantity"]) == Decimal("7.000")
    assert Decimal(data["movement"]["quantity"]) == Decimal("3.000")
    assert data["movement"]["reason"] == "Physical stock audit recount"


def test_stock_movement_history_newest_first(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(current_stock="5.000"),
    ).json()

    client.post(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}/stock/in",
        headers={"Authorization": f"Bearer {token}"},
        json={"quantity": "5.000", "reason": "Restock", "reference_number": "REF-2"},
    )
    client.post(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}/stock/out",
        headers={"Authorization": f"Bearer {token}"},
        json={"quantity": "2.000", "reason": "Sample", "reference_number": "REF-3"},
    )

    hist = client.get(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}/stock/movements?skip=0&limit=10",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert hist.status_code == 200
    body = hist.json()
    assert body["total"] == 3
    types = [item["movement_type"] for item in body["items"]]
    assert types == ["OUT", "IN", "IN"]
    assert body["items"][0]["reference_number"] == "REF-3"


def test_stock_change_and_movement_are_atomic(
    client: TestClient, db_session: Session
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(current_stock="10.000"),
    ).json()

    with patch.object(
        db_session, "commit", side_effect=RuntimeError("Simulated DB failure")
    ):
        with pytest.raises(RuntimeError):
            client.post(
                f"/api/v1/businesses/{biz_id}/products/{prod['id']}/stock/in",
                headers={"Authorization": f"Bearer {token}"},
                json={"quantity": "5.000"},
            )
    db_session.rollback()

    fetched = client.get(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert Decimal(fetched.json()["current_stock"]) == Decimal("10.000")


def test_low_stock_and_out_of_stock_filtering(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)

    # Normal stock (10 > 3)
    client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(
            product_name="Healthy Stock Item",
            sku="OK-1",
            current_stock="10.000",
            low_stock_threshold="3.000",
        ),
    )
    # Low stock (2 <= 5)
    client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(
            product_name="Low Stock Item",
            sku="LOW-1",
            current_stock="2.000",
            low_stock_threshold="5.000",
        ),
    )
    # Out of stock (0 <= 5)
    client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(
            product_name="Zero Stock Item",
            sku="ZERO-1",
            current_stock="0.000",
            low_stock_threshold="5.000",
        ),
    )

    low = client.get(
        f"/api/v1/businesses/{biz_id}/inventory/low-stock",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert low.status_code == 200
    low_names = [item["product_name"] for item in low.json()]
    assert low_names == ["Zero Stock Item", "Low Stock Item"]
    assert low.json()[0]["is_out_of_stock"] is True
    assert low.json()[1]["is_out_of_stock"] is False

    oos = client.get(
        f"/api/v1/businesses/{biz_id}/inventory/low-stock?out_of_stock_only=true",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert oos.status_code == 200
    assert [item["product_name"] for item in oos.json()] == ["Zero Stock Item"]


def test_inventory_summary(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)

    # 10 units * 100.00 = 1000.00
    client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(
            product_name="Item A",
            sku="SUM-A",
            purchase_price="100.00",
            selling_price="150.00",
            current_stock="10.000",
            low_stock_threshold="2.000",
        ),
    )
    # 2 units * 250.50 = 501.00 (low stock)
    client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(
            product_name="Item B",
            sku="SUM-B",
            purchase_price="250.50",
            selling_price="350.00",
            current_stock="2.000",
            low_stock_threshold="5.000",
        ),
    )
    # 0 units (zero + low stock)
    client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json=_product_payload(
            product_name="Item C",
            sku="SUM-C",
            purchase_price="50.00",
            selling_price="80.00",
            current_stock="0.000",
            low_stock_threshold="3.000",
        ),
    )

    summary = client.get(
        f"/api/v1/businesses/{biz_id}/inventory/summary",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert summary.status_code == 200
    data = summary.json()
    assert data["total_active_products"] == 3
    assert Decimal(data["total_units_in_stock"]) == Decimal("12.000")
    assert data["zero_stock_products"] == 1
    assert data["low_stock_products"] == 2
    assert Decimal(data["total_inventory_purchase_value"]) == Decimal("1501.00")


def test_concurrent_stock_out_cannot_make_negative_stock(tmp_path) -> None:
    db_file = tmp_path / "concurrent_stock.db"
    concurrent_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    ConcurrentSessionLocal = sessionmaker(
        bind=concurrent_engine,
        autoflush=False,
        autocommit=False,
    )
    for table in TABLES:
        table.create(bind=concurrent_engine, checkfirst=True)

    setup_session = ConcurrentSessionLocal()
    try:
        user = User(
            full_name="Concurrent Owner",
            email="concurrent@example.com",
            password_hash="hashed",
        )
        setup_session.add(user)
        setup_session.flush()
        biz = Business(
            business_name="Concurrent Store",
            business_type="Retail store",
            owner_id=user.id,
        )
        setup_session.add(biz)
        setup_session.flush()
        prod = Product(
            business_id=biz.id,
            product_name="Concurrent Item",
            purchase_price=Decimal("10.00"),
            selling_price=Decimal("20.00"),
            current_stock=Decimal("5.000"),
        )
        setup_session.add(prod)
        setup_session.commit()
        biz_id = biz.id
        product_id = prod.id
    finally:
        setup_session.close()

    def attempt_remove() -> bool:
        session = ConcurrentSessionLocal()
        try:
            remove_stock(
                session,
                biz_id,
                product_id,
                StockOutRequest(quantity=Decimal("3.000"), reason="Concurrent order"),
            )
            return True
        except HTTPException:
            return False
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(lambda _: attempt_remove(), range(4)))

    # Initial stock is 5.000, each removal is 3.000 -> at most 1 can succeed!
    assert results.count(True) == 1
    assert results.count(False) == 3

    verify_session = ConcurrentSessionLocal()
    try:
        product = verify_session.execute(
            select(Product).where(Product.id == product_id)
        ).scalar_one()
        assert Decimal(product.current_stock) == Decimal("2.000")
    finally:
        verify_session.close()
        concurrent_engine.dispose()
