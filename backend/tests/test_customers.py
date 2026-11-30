"""Automated tests for Customer Management and CRM APIs (Milestone 5)."""
from __future__ import annotations

import os
import sys
from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.database.connection import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.business import Business  # noqa: E402
from app.models.business_member import BusinessMember  # noqa: E402
from app.models.customer import Customer  # noqa: E402
from app.models.payment import Payment  # noqa: E402
from app.models.product import Product  # noqa: E402
from app.models.sale import Sale  # noqa: E402
from app.models.sale_item import SaleItem  # noqa: E402
from app.models.stock_movement import StockMovement  # noqa: E402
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
]


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create isolated in-memory tables for customer & CRM tests."""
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
    name: str = "Kavita Joshi",
    email: str = "kavita@example.com",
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
    name: str = "Kavita Jewellery",
    business_type: str = "Jewellery shop",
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


def _create_product(
    client: TestClient,
    token: str,
    biz_id: int,
    name: str = "Silver Anklet",
    sku: str = "ANK-01",
    selling_price: str = "1000.00",
    stock: str = "50.000",
) -> dict:
    resp = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "product_name": name,
            "sku": sku,
            "unit": "pair",
            "purchase_price": "700.00",
            "selling_price": selling_price,
            "current_stock": stock,
        },
    )
    assert resp.status_code == 201
    return resp.json()


def _create_customer(
    client: TestClient,
    token: str,
    biz_id: int,
    **overrides: object,
) -> dict:
    payload: dict[str, object] = {
        "name": "Priya Nair",
        "phone": "+91 9876501234",
        "email": "priya@example.com",
        "address": "MG Road",
        "city": "Kochi",
        "state": "Kerala",
        "pincode": "682001",
        "notes": "Prefers bridal silver",
    }
    payload.update(overrides)
    resp = client.post(
        f"/api/v1/businesses/{biz_id}/customers/",
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
    )
    return {"status": resp.status_code, "data": resp.json()}


# ---------------------------------------------------------------------------
# Customer Creation & Management Tests (1 - 14)
# ---------------------------------------------------------------------------


def test_create_customer_success_without_email(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)

    res = _create_customer(
        client,
        token,
        biz_id,
        name="Sita Devi",
        phone="+91 9123456789",
        email=None,
    )
    assert res["status"] == 201
    data = res["data"]
    assert data["customer_name"] == "Sita Devi"
    assert data["business_id"] == biz_id
    assert data["email"] is None
    assert data["is_active"] is True


def test_create_customer_unauthenticated_and_non_member(
    client: TestClient,
) -> None:
    _, token_owner = _create_user_and_login(client, email="c_owner@example.com")
    _, token_other = _create_user_and_login(client, email="c_other@example.com")
    biz_id = _create_business(client, token_owner)

    assert (
        client.post(
            f"/api/v1/businesses/{biz_id}/customers/",
            json={"name": "No Auth"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            f"/api/v1/businesses/{biz_id}/customers/",
            headers={"Authorization": f"Bearer {token_other}"},
            json={"name": "Outsider"},
        ).status_code
        == 404
    )


def test_validate_required_name_and_email_format(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)

    # Blank name
    assert _create_customer(client, token, biz_id, name="   ")["status"] == 422
    # Invalid email
    assert (
        _create_customer(client, token, biz_id, email="invalid-email")["status"]
        == 422
    )


def test_duplicate_customer_matching_per_business(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_1 = _create_business(client, token, name="Shop 1")
    biz_2 = _create_business(client, token, name="Shop 2")

    first = _create_customer(
        client, token, biz_1, name="Rani Verma", phone="+91 9876543210"
    )
    assert first["status"] == 201

    # Same name + same phone in same business -> 409
    dup = _create_customer(
        client, token, biz_1, name="rani verma", phone="919876543210"
    )
    assert dup["status"] == 409

    # Different name with same phone (e.g., family member) -> allowed
    family = _create_customer(
        client, token, biz_1, name="Mohan Verma", phone="+91 9876543210", email=None
    )
    assert family["status"] == 201

    # Same customer in a DIFFERENT business -> allowed
    other_biz = _create_customer(
        client, token, biz_2, name="Rani Verma", phone="+91 9876543210"
    )
    assert other_biz["status"] == 201


def test_list_and_search_customers_and_cross_business_isolation(
    client: TestClient,
) -> None:
    _, token_a = _create_user_and_login(client, email="ca@example.com")
    _, token_b = _create_user_and_login(client, email="cb@example.com")
    biz_a = _create_business(client, token_a, name="Biz A")
    biz_b = _create_business(client, token_b, name="Biz B")

    cust_a = _create_customer(
        client, token_a, biz_a, name="Arjun Mehta", phone="+91 9000011111"
    )["data"]
    _create_customer(
        client, token_a, biz_a, name="Zoya Khan", phone="+91 9000022222", email="zoya@example.com"
    )
    _create_customer(
        client, token_b, biz_b, name="BizB Customer", phone="+91 9000033333"
    )

    # Search by name
    by_name = client.get(
        f"/api/v1/businesses/{biz_a}/customers/?search=arjun",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert by_name.status_code == 200
    assert by_name.json()["total"] == 1
    assert by_name.json()["items"][0]["customer_name"] == "Arjun Mehta"

    # Search by phone
    by_phone = client.get(
        f"/api/v1/businesses/{biz_a}/customers/?search=9000022222",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert by_phone.json()["total"] == 1
    assert by_phone.json()["items"][0]["customer_name"] == "Zoya Khan"

    # Cross-business access blocked
    assert (
        client.get(
            f"/api/v1/businesses/{biz_a}/customers/{cust_a['id']}",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/businesses/{biz_b}/customers/{cust_a['id']}",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )


def test_update_customer_and_block_unauthorized_and_id_changes(
    client: TestClient, db_session: Session
) -> None:
    _, token_owner = _create_user_and_login(client, email="u_owner@example.com")
    staff_id, token_staff = _create_user_and_login(client, email="u_staff@example.com")
    biz_id = _create_business(client, token_owner)
    cust = _create_customer(client, token_owner, biz_id)["data"]

    db_session.add(
        BusinessMember(user_id=staff_id, business_id=biz_id, role="staff")
    )
    db_session.commit()

    # Unauthorized staff cannot update
    assert (
        client.put(
            f"/api/v1/businesses/{biz_id}/customers/{cust['id']}",
            headers={"Authorization": f"Bearer {token_staff}"},
            json={"name": "Hacked"},
        ).status_code
        == 403
    )

    # Owner updates successfully
    upd = client.put(
        f"/api/v1/businesses/{biz_id}/customers/{cust['id']}",
        headers={"Authorization": f"Bearer {token_owner}"},
        json={"name": "Priya Menon", "city": "Thrissur"},
    )
    assert upd.status_code == 200
    assert upd.json()["customer_name"] == "Priya Menon"
    assert upd.json()["city"] == "Thrissur"

    # Changing business_id is rejected
    assert (
        client.put(
            f"/api/v1/businesses/{biz_id}/customers/{cust['id']}",
            headers={"Authorization": f"Bearer {token_owner}"},
            json={"business_id": 999},
        ).status_code
        == 422
    )


def test_deactivate_customer_preserves_history_and_reactivate(
    client: TestClient,
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = _create_product(client, token, biz_id)
    cust = _create_customer(client, token, biz_id)["data"]

    sale = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
            "amount_paid": "1000.00",
        },
    )
    assert sale.status_code == 201

    # Deactivate
    deact = client.delete(
        f"/api/v1/businesses/{biz_id}/customers/{cust['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    # Inactive customer cannot be selected for new sales
    blocked_sale = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
        },
    )
    assert blocked_sale.status_code == 400

    # Historical purchase history remains accessible
    hist = client.get(
        f"/api/v1/businesses/{biz_id}/customers/{cust['id']}/purchase-history",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert hist.status_code == 200
    assert hist.json()["total"] == 1

    # Reactivate
    react = client.post(
        f"/api/v1/businesses/{biz_id}/customers/{cust['id']}/reactivate",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert react.status_code == 200
    assert react.json()["is_active"] is True

    # Can now place new sale again
    ok_sale = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
        },
    )
    assert ok_sale.status_code == 201


# ---------------------------------------------------------------------------
# Purchase History, Balances & Payments Tests (15 - 26)
# ---------------------------------------------------------------------------


def test_purchase_history_excludes_cancelled_and_supports_date_filters(
    client: TestClient,
) -> None:
    _, token_a = _create_user_and_login(client, email="ph_a@example.com")
    _, token_b = _create_user_and_login(client, email="ph_b@example.com")
    biz_a = _create_business(client, token_a, name="Biz A")
    prod = _create_product(client, token_a, biz_a)
    cust = _create_customer(client, token_a, biz_a)["data"]

    now = datetime.now(timezone.utc)
    old_date = now - timedelta(days=15)

    # Recent completed sale
    client.post(
        f"/api/v1/businesses/{biz_a}/sales/",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": "2.000"}],
            "sale_date": now.isoformat(),
        },
    )
    # Cancelled sale (must be excluded by default)
    to_cancel = client.post(
        f"/api/v1/businesses/{biz_a}/sales/",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
            "sale_date": now.isoformat(),
        },
    ).json()
    client.post(
        f"/api/v1/businesses/{biz_a}/sales/{to_cancel['id']}/cancel",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"reason": "Returned"},
    )
    # Older sale
    client.post(
        f"/api/v1/businesses/{biz_a}/sales/",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
            "sale_date": old_date.isoformat(),
        },
    )

    hist = client.get(
        f"/api/v1/businesses/{biz_a}/customers/{cust['id']}/purchase-history",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert hist.status_code == 200
    assert hist.json()["total"] == 2
    assert hist.json()["items"][0]["items"][0]["product_name"] == "Silver Anklet"

    # Date range filter (last 2 days)
    recent_start = (now - timedelta(days=2)).isoformat()
    filtered = client.get(
        f"/api/v1/businesses/{biz_a}/customers/{cust['id']}/purchase-history",
        params={"start_date": recent_start},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    # Cross-business purchase history blocked
    assert (
        client.get(
            f"/api/v1/businesses/{biz_a}/customers/{cust['id']}/purchase-history",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )


def test_customer_balances_payments_overpayment_and_cancellation(
    client: TestClient,
) -> None:
    _, token_a = _create_user_and_login(client, email="bal_a@example.com")
    _, token_b = _create_user_and_login(client, email="bal_b@example.com")
    biz_a = _create_business(client, token_a, name="Biz A")
    prod = _create_product(
        client, token_a, biz_a, selling_price="1000.00", stock="50.000"
    )
    cust = _create_customer(client, token_a, biz_a)["data"]

    # 1. Paid sale (1000)
    client.post(
        f"/api/v1/businesses/{biz_a}/sales/",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
            "amount_paid": "1000.00",
            "payment_method": "upi",
        },
    )
    # 2. Partially paid sale (1000 total, 300 initial + 200 later = 500 paid, 500 due)
    partial = client.post(
        f"/api/v1/businesses/{biz_a}/sales/",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
            "amount_paid": "300.00",
            "payment_method": "cash",
        },
    ).json()
    client.post(
        f"/api/v1/businesses/{biz_a}/sales/{partial['id']}/payments",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"amount": "200.00", "payment_method": "upi", "reference_number": "UPI-99"},
    )
    # Overpayment rejected
    assert (
        client.post(
            f"/api/v1/businesses/{biz_a}/sales/{partial['id']}/payments",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"amount": "600.00", "payment_method": "cash"},
        ).status_code
        == 400
    )

    # 3. Unpaid sale (1000)
    client.post(
        f"/api/v1/businesses/{biz_a}/sales/",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
            "amount_paid": "0.00",
        },
    )
    # 4. Cancelled sale with 400 payment
    to_cancel = client.post(
        f"/api/v1/businesses/{biz_a}/sales/",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
            "amount_paid": "400.00",
            "payment_method": "card",
        },
    ).json()
    client.post(
        f"/api/v1/businesses/{biz_a}/sales/{to_cancel['id']}/cancel",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"reason": "Order cancelled"},
    )

    bal = client.get(
        f"/api/v1/businesses/{biz_a}/customers/{cust['id']}/balance",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert bal.status_code == 200
    b = bal.json()
    assert Decimal(b["total_completed_sale_value"]) == Decimal("3000.00")
    assert Decimal(b["total_successful_payments"]) == Decimal("1500.00")
    assert Decimal(b["total_outstanding_balance"]) == Decimal("1500.00")
    assert b["unpaid_invoices_count"] == 1
    assert b["partially_paid_invoices_count"] == 1
    assert b["fully_paid_invoices_count"] == 1
    assert b["cancelled_sales_count"] == 1
    assert Decimal(b["cancelled_sales_payments_total"]) == Decimal("400.00")

    # Payment history (4 payment records total across all sales)
    pay_hist = client.get(
        f"/api/v1/businesses/{biz_a}/customers/{cust['id']}/payments",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert pay_hist.status_code == 200
    assert pay_hist.json()["total"] == 4

    # Cross-business payment history blocked
    assert (
        client.get(
            f"/api/v1/businesses/{biz_a}/customers/{cust['id']}/payments",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )


# ---------------------------------------------------------------------------
# Customer Summary & Top Customers Tests (27 - 30)
# ---------------------------------------------------------------------------


def test_customer_summary_and_top_customers(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = _create_product(
        client, token, biz_id, selling_price="500.00", stock="50.000"
    )

    c1 = _create_customer(client, token, biz_id, name="Repeat Buyer", phone="+91 9111111111")["data"]
    c2 = _create_customer(client, token, biz_id, name="Single Buyer", phone="+91 9222222222", email=None)["data"]
    _create_customer(client, token, biz_id, name="No Purchase Yet", phone="+91 9333333333", email=None)

    # c1: 2 sales totaling 1500, paid 1000, balance 500
    client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "customer_id": c1["id"],
            "items": [{"product_id": prod["id"], "quantity": "2.000"}],
            "amount_paid": "1000.00",
        },
    )
    client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "customer_id": c1["id"],
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
            "amount_paid": "0.00",
        },
    )
    # c2: 1 sale totaling 500, paid 500
    client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "customer_id": c2["id"],
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
            "amount_paid": "500.00",
        },
    )

    summary = client.get(
        f"/api/v1/businesses/{biz_id}/customers/summary",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert summary.status_code == 200
    s = summary.json()
    assert s["total_active_customers"] == 3
    assert s["new_customers"] == 3
    assert s["customers_with_completed_purchases"] == 2
    assert s["customers_with_outstanding_balances"] == 1
    assert Decimal(s["total_customer_outstanding_amount"]) == Decimal("500.00")
    assert s["repeat_customers"] == 1
    assert s["customers_with_no_purchases"] == 1

    top = client.get(
        f"/api/v1/businesses/{biz_id}/customers/top-customers",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert top.status_code == 200
    items = top.json()["items"]
    assert len(items) == 2
    assert items[0]["customer_name"] == "Repeat Buyer"
    assert items[0]["number_of_purchases"] == 2
    assert Decimal(items[0]["total_purchase_value"]) == Decimal("1500.00")
    assert Decimal(items[0]["outstanding_balance"]) == Decimal("500.00")
    assert items[1]["customer_name"] == "Single Buyer"
