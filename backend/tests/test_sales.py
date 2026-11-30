"""Automated tests for Sales and Billing Management (Milestone 4)."""
from __future__ import annotations

import os
import sys
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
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
from app.models.customer import Customer  # noqa: E402
from app.models.payment import Payment  # noqa: E402
from app.models.product import Product  # noqa: E402
from app.models.sale import Sale  # noqa: E402
from app.models.sale_item import SaleItem  # noqa: E402
from app.models.stock_movement import StockMovement  # noqa: E402
from app.models.user import User  # noqa: E402
from app.schemas.sale import SaleCreate, SaleItemCreate  # noqa: E402
from app.services.sale_service import create_sale  # noqa: E402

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
    """Create isolated in-memory tables for sales & billing tests."""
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
    name: str = "Meena Patel",
    email: str = "meena@example.com",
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
    name: str = "Meena Textiles",
    business_type: str = "Saree shop",
) -> int:
    resp = client.post(
        "/api/v1/businesses/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_name": name,
            "business_type": business_type,
            "phone": "+91 9876543210",
            "city": "Surat",
            "state": "Gujarat",
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def _create_product(
    client: TestClient,
    token: str,
    biz_id: int,
    name: str = "Cotton Kurta",
    sku: str | None = "KURTA-01",
    purchase_price: str = "300.00",
    selling_price: str = "500.00",
    stock: str = "20.000",
    is_active: bool = True,
) -> dict:
    resp = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "product_name": name,
            "sku": sku,
            "unit": "piece",
            "purchase_price": purchase_price,
            "selling_price": selling_price,
            "current_stock": stock,
            "is_active": is_active,
        },
    )
    assert resp.status_code == 201
    return resp.json()


# ---------------------------------------------------------------------------
# Sale Creation Tests (1 - 16)
# ---------------------------------------------------------------------------


def test_create_sale_single_product_and_snapshots(
    client: TestClient, db_session: Session
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = _create_product(
        client,
        token,
        biz_id,
        purchase_price="300.00",
        selling_price="500.00",
        stock="10.000",
    )

    resp = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "items": [{"product_id": prod["id"], "quantity": "2.000"}],
            "amount_paid": "1000.00",
            "payment_method": "upi",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["invoice_number"] == "INV-000001"
    assert Decimal(data["total_amount"]) == Decimal("1000.00")
    assert data["payment_status"] == "paid"
    assert data["sale_status"] == "completed"
    assert data["items"][0]["product_name_snapshot"] == "Cotton Kurta"
    assert Decimal(data["items"][0]["unit_price"]) == Decimal("500.00")
    assert Decimal(data["items"][0]["purchase_price_at_sale"]) == Decimal("300.00")

    # Stock reduced from 10 to 8
    prod_after = client.get(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert Decimal(prod_after["current_stock"]) == Decimal("8.000")

    # StockMovement OUT created
    movements = db_session.execute(
        select(StockMovement).where(
            StockMovement.product_id == prod["id"],
            StockMovement.movement_type == "OUT",
        )
    ).scalars().all()
    assert len(movements) == 1
    assert movements[0].reference_number == "INV-000001"

    # Update product prices later -> historical sale snapshot must remain unchanged
    client.put(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}",
        headers={"Authorization": f"Bearer {token}"},
        json={"purchase_price": "400.00", "selling_price": "650.00"},
    )
    sale_again = client.get(
        f"/api/v1/businesses/{biz_id}/sales/{data['id']}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert Decimal(sale_again["items"][0]["purchase_price_at_sale"]) == Decimal("300.00")
    assert Decimal(sale_again["items"][0]["unit_price"]) == Decimal("500.00")


def test_create_sale_multiple_products_and_unique_invoices(
    client: TestClient,
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    p1 = _create_product(
        client, token, biz_id, name="Item 1", sku="SKU-1", selling_price="100.00", stock="10"
    )
    p2 = _create_product(
        client, token, biz_id, name="Item 2", sku="SKU-2", selling_price="250.00", stock="10"
    )

    s1 = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "items": [
                {"product_id": p1["id"], "quantity": "2.000"},
                {"product_id": p2["id"], "quantity": "1.000"},
            ],
            "discount_amount": "50.00",
            "tax_amount": "20.00",
            "amount_paid": "420.00",
            "payment_method": "cash",
        },
    )
    assert s1.status_code == 201
    assert s1.json()["invoice_number"] == "INV-000001"
    assert Decimal(s1.json()["subtotal"]) == Decimal("450.00")
    assert Decimal(s1.json()["total_amount"]) == Decimal("420.00")

    s2 = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={"items": [{"product_id": p1["id"], "quantity": "1.000"}]},
    )
    assert s2.status_code == 201
    assert s2.json()["invoice_number"] == "INV-000002"


def test_create_sale_unauthenticated_and_non_member_rejected(
    client: TestClient,
) -> None:
    _, token_owner = _create_user_and_login(client, email="s_owner@example.com")
    _, token_other = _create_user_and_login(client, email="s_other@example.com")
    biz_id = _create_business(client, token_owner)

    assert (
        client.post(
            f"/api/v1/businesses/{biz_id}/sales/",
            json={"items": [{"product_id": 1, "quantity": "1"}]},
        ).status_code
        == 401
    )
    assert (
        client.post(
            f"/api/v1/businesses/{biz_id}/sales/",
            headers={"Authorization": f"Bearer {token_other}"},
            json={"items": [{"product_id": 1, "quantity": "1"}]},
        ).status_code
        == 404
    )


def test_reject_other_business_product_inactive_zero_neg_stock_discount_customer(
    client: TestClient, db_session: Session
) -> None:
    _, token_a = _create_user_and_login(client, email="a_sale@example.com")
    _, token_b = _create_user_and_login(client, email="b_sale@example.com")
    biz_a = _create_business(client, token_a, name="Biz A")
    biz_b = _create_business(client, token_b, name="Biz B")

    prod_a = _create_product(client, token_a, biz_a, stock="5.000", selling_price="100.00")
    prod_b = _create_product(client, token_b, biz_b, sku="B-1", stock="5.000")
    inactive_a = _create_product(
        client, token_a, biz_a, name="Inactive", sku="INACT-1", is_active=False
    )

    cust_b = Customer(business_id=biz_b, customer_name="Other Biz Customer")
    db_session.add(cust_b)
    db_session.commit()

    # Product belonging to another business
    assert (
        client.post(
            f"/api/v1/businesses/{biz_a}/sales/",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"items": [{"product_id": prod_b["id"], "quantity": "1"}]},
        ).status_code
        == 404
    )
    # Inactive product
    assert (
        client.post(
            f"/api/v1/businesses/{biz_a}/sales/",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"items": [{"product_id": inactive_a["id"], "quantity": "1"}]},
        ).status_code
        == 400
    )
    # Zero and negative quantity
    assert (
        client.post(
            f"/api/v1/businesses/{biz_a}/sales/",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"items": [{"product_id": prod_a["id"], "quantity": "0"}]},
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/businesses/{biz_a}/sales/",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"items": [{"product_id": prod_a["id"], "quantity": "-1"}]},
        ).status_code
        == 422
    )
    # Insufficient stock
    assert (
        client.post(
            f"/api/v1/businesses/{biz_a}/sales/",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"items": [{"product_id": prod_a["id"], "quantity": "10"}]},
        ).status_code
        == 400
    )
    # Invalid discount > subtotal
    assert (
        client.post(
            f"/api/v1/businesses/{biz_a}/sales/",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "items": [{"product_id": prod_a["id"], "quantity": "1"}],
                "discount_amount": "500.00",
            },
        ).status_code
        == 400
    )
    # Customer belonging to another business
    assert (
        client.post(
            f"/api/v1/businesses/{biz_a}/sales/",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "customer_id": cust_b.id,
                "items": [{"product_id": prod_a["id"], "quantity": "1"}],
            },
        ).status_code
        == 404
    )


# ---------------------------------------------------------------------------
# Payments Tests (17 - 22)
# ---------------------------------------------------------------------------


def test_payments_full_partial_unpaid_multiple_and_overpayment(
    client: TestClient,
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = _create_product(
        client, token, biz_id, selling_price="500.00", stock="20.000"
    )

    # Unpaid sale
    unpaid = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "items": [{"product_id": prod["id"], "quantity": "2.000"}],
            "amount_paid": "0.00",
        },
    ).json()
    assert unpaid["payment_status"] == "unpaid"
    assert Decimal(unpaid["balance_due"]) == Decimal("1000.00")

    # Partial payment #1
    p1 = client.post(
        f"/api/v1/businesses/{biz_id}/sales/{unpaid['id']}/payments",
        headers={"Authorization": f"Bearer {token}"},
        json={"amount": "400.00", "payment_method": "cash"},
    )
    assert p1.status_code == 201

    sale_mid = client.get(
        f"/api/v1/businesses/{biz_id}/sales/{unpaid['id']}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert sale_mid["payment_status"] == "partially_paid"
    assert Decimal(sale_mid["balance_due"]) == Decimal("600.00")

    # Overpayment rejected
    over = client.post(
        f"/api/v1/businesses/{biz_id}/sales/{unpaid['id']}/payments",
        headers={"Authorization": f"Bearer {token}"},
        json={"amount": "700.00", "payment_method": "upi"},
    )
    assert over.status_code == 400

    # Final payment #2
    p2 = client.post(
        f"/api/v1/businesses/{biz_id}/sales/{unpaid['id']}/payments",
        headers={"Authorization": f"Bearer {token}"},
        json={"amount": "600.00", "payment_method": "upi"},
    )
    assert p2.status_code == 201

    sale_paid = client.get(
        f"/api/v1/businesses/{biz_id}/sales/{unpaid['id']}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert sale_paid["payment_status"] == "paid"
    assert Decimal(sale_paid["balance_due"]) == Decimal("0.00")
    assert len(sale_paid["payments"]) == 2


# ---------------------------------------------------------------------------
# Cancellation Tests (23 - 28)
# ---------------------------------------------------------------------------


def test_cancel_sale_restores_stock_preserves_payments_and_prevents_repeat(
    client: TestClient, db_session: Session
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = _create_product(
        client, token, biz_id, selling_price="200.00", stock="10.000"
    )

    sale = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "items": [{"product_id": prod["id"], "quantity": "3.000"}],
            "amount_paid": "600.00",
            "payment_method": "card",
        },
    ).json()

    cancelled = client.post(
        f"/api/v1/businesses/{biz_id}/sales/{sale['id']}/cancel",
        headers={"Authorization": f"Bearer {token}"},
        json={"reason": "Customer returned items"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["sale_status"] == "cancelled"
    assert cancelled.json()["cancellation_reason"] == "Customer returned items"
    assert len(cancelled.json()["payments"]) == 1

    # Stock restored back to 10.000
    prod_after = client.get(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert Decimal(prod_after["current_stock"]) == Decimal("10.000")

    # Reversal IN movement recorded
    reversals = db_session.execute(
        select(StockMovement).where(
            StockMovement.product_id == prod["id"],
            StockMovement.reference_type == "sale_cancellation",
        )
    ).scalars().all()
    assert len(reversals) == 1
    assert reversals[0].movement_type == "IN"

    # Repeated cancellation rejected
    repeat = client.post(
        f"/api/v1/businesses/{biz_id}/sales/{sale['id']}/cancel",
        headers={"Authorization": f"Bearer {token}"},
        json={"reason": "Retry"},
    )
    assert repeat.status_code == 400


def test_failed_cancellation_rolls_back_safely(
    client: TestClient, db_session: Session
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = _create_product(client, token, biz_id, stock="10.000")
    sale = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={"items": [{"product_id": prod["id"], "quantity": "4.000"}]},
    ).json()

    with patch.object(
        db_session, "commit", side_effect=RuntimeError("Simulated DB failure")
    ):
        with pytest.raises(RuntimeError):
            client.post(
                f"/api/v1/businesses/{biz_id}/sales/{sale['id']}/cancel",
                headers={"Authorization": f"Bearer {token}"},
                json={"reason": "Should rollback"},
            )
    db_session.rollback()

    sale_after = client.get(
        f"/api/v1/businesses/{biz_id}/sales/{sale['id']}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert sale_after["sale_status"] == "completed"
    prod_after = client.get(
        f"/api/v1/businesses/{biz_id}/products/{prod['id']}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert Decimal(prod_after["current_stock"]) == Decimal("6.000")


# ---------------------------------------------------------------------------
# Sales Reports, Invoice, Security & Concurrency Tests (29 - 36)
# ---------------------------------------------------------------------------


def test_sales_summary_gross_profit_date_filter_and_excludes_cancelled(
    client: TestClient,
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    prod = _create_product(
        client,
        token,
        biz_id,
        purchase_price="300.00",
        selling_price="500.00",
        stock="20.000",
    )

    now = datetime.now(timezone.utc)
    # Completed sale today: 2 * 500 = 1000 subtotal, 100 discount, 90 tax -> 990 grand total, COGS = 600, profit = (990 - 90) - 600 = 300
    client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "items": [{"product_id": prod["id"], "quantity": "2.000"}],
            "discount_amount": "100.00",
            "tax_amount": "90.00",
            "amount_paid": "500.00",
            "sale_date": now.isoformat(),
        },
    )

    # Cancelled sale today (must be excluded from summary)
    to_cancel = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
            "sale_date": now.isoformat(),
        },
    ).json()
    client.post(
        f"/api/v1/businesses/{biz_id}/sales/{to_cancel['id']}/cancel",
        headers={"Authorization": f"Bearer {token}"},
        json={"reason": "Void"},
    )

    # Older sale (10 days ago)
    old_date = now - timedelta(days=10)
    client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
            "amount_paid": "500.00",
            "sale_date": old_date.isoformat(),
        },
    )

    today_summary = client.get(
        f"/api/v1/businesses/{biz_id}/sales/summary?period=today",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert today_summary.status_code == 200
    s = today_summary.json()
    assert s["total_sales"] == 1
    assert Decimal(s["total_sales_revenue"]) == Decimal("990.00")
    assert Decimal(s["total_amount_collected"]) == Decimal("500.00")
    assert Decimal(s["total_pending_amount"]) == Decimal("490.00")
    assert Decimal(s["total_discounts"]) == Decimal("100.00")
    assert Decimal(s["total_tax_collected"]) == Decimal("90.00")
    assert Decimal(s["total_cost_of_goods_sold"]) == Decimal("600.00")
    assert Decimal(s["gross_profit"]) == Decimal("300.00")


def test_cross_business_sale_and_invoice_access_prevented(
    client: TestClient,
) -> None:
    _, token_a = _create_user_and_login(client, email="inv_a@example.com")
    _, token_b = _create_user_and_login(client, email="inv_b@example.com")
    biz_a = _create_business(client, token_a, name="Biz A")
    prod_a = _create_product(client, token_a, biz_a)

    sale = client.post(
        f"/api/v1/businesses/{biz_a}/sales/",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"items": [{"product_id": prod_a["id"], "quantity": "1"}]},
    ).json()

    # Owner A can retrieve invoice
    inv = client.get(
        f"/api/v1/businesses/{biz_a}/sales/{sale['id']}/invoice",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert inv.status_code == 200
    assert inv.json()["invoice_number"] == sale["invoice_number"]
    assert inv.json()["business"]["business_name"] == "Biz A"

    # User B cannot access sale or invoice
    assert (
        client.get(
            f"/api/v1/businesses/{biz_a}/sales/{sale['id']}",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/businesses/{biz_a}/sales/{sale['id']}/invoice",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )


def test_multi_item_sale_rollback_when_later_item_fails(
    client: TestClient,
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    p1 = _create_product(
        client, token, biz_id, name="P1", sku="RB-1", stock="10.000"
    )
    p2 = _create_product(
        client, token, biz_id, name="P2", sku="RB-2", stock="1.000"
    )

    resp = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "items": [
                {"product_id": p1["id"], "quantity": "3.000"},
                {"product_id": p2["id"], "quantity": "5.000"},
            ]
        },
    )
    assert resp.status_code == 400

    # P1 stock must remain 10.000 (entire transaction rolled back)
    p1_after = client.get(
        f"/api/v1/businesses/{biz_id}/products/{p1['id']}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert Decimal(p1_after["current_stock"]) == Decimal("10.000")


def test_concurrent_sales_cannot_create_negative_stock(tmp_path) -> None:
    db_file = tmp_path / "concurrent_sales.db"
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

    setup = ConcurrentSessionLocal()
    try:
        user = User(
            full_name="Seller",
            email="seller@example.com",
            password_hash="hashed",
        )
        setup.add(user)
        setup.flush()
        biz = Business(
            business_name="Concurrent Shop",
            business_type="Retail store",
            owner_id=user.id,
        )
        setup.add(biz)
        setup.flush()
        prod = Product(
            business_id=biz.id,
            product_name="Last Unit Item",
            purchase_price=Decimal("50.00"),
            selling_price=Decimal("100.00"),
            current_stock=Decimal("1.000"),
        )
        setup.add(prod)
        setup.commit()
        biz_id = biz.id
        user_id = user.id
        product_id = prod.id
    finally:
        setup.close()

    def attempt_sale() -> bool:
        session = ConcurrentSessionLocal()
        try:
            biz_obj = session.get(Business, biz_id)
            user_obj = session.get(User, user_id)
            create_sale(
                session,
                biz_obj,
                user_obj,
                SaleCreate(
                    items=[SaleItemCreate(product_id=product_id, quantity=Decimal("1.000"))]
                ),
            )
            return True
        except HTTPException:
            session.rollback()
            return False
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(lambda _: attempt_sale(), range(4)))

    assert results.count(True) == 1
    assert results.count(False) == 3

    verify = ConcurrentSessionLocal()
    try:
        prod_after = verify.get(Product, product_id)
        assert Decimal(prod_after.current_stock) == Decimal("0.000")
    finally:
        verify.close()
        concurrent_engine.dispose()
