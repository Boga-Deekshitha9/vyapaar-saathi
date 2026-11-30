"""Automated tests for Expense Management (Milestone 6) and Reports & Analytics (Milestone 7)."""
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
from app.models.expense import Expense  # noqa: E402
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
    Expense.__table__,
]


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create isolated in-memory tables for expense & reporting tests."""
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
    name: str = "Vikram Desai",
    email: str = "vikram@example.com",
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
    name: str = "Desai Kirana & General",
    business_type: str = "Retail store",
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


def _create_expense(
    client: TestClient,
    token: str,
    biz_id: int,
    **overrides: object,
) -> dict:
    payload: dict[str, object] = {
        "title": "Shop Monthly Rent",
        "category": "rent",
        "description": "November rent",
        "amount": "15000.00",
        "payment_method": "bank_transfer",
        "vendor_name": "Sharma Properties",
        "reference_number": "NEFT-101",
    }
    payload.update(overrides)
    resp = client.post(
        f"/api/v1/businesses/{biz_id}/expenses/",
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
    )
    return {"status": resp.status_code, "data": resp.json()}


# ---------------------------------------------------------------------------
# Expense Tests (1 - 15)
# ---------------------------------------------------------------------------


def test_create_expense_success_and_normalizes_category(client: TestClient) -> None:
    user_id, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)

    res = _create_expense(client, token, biz_id)
    assert res["status"] == 201
    data = res["data"]
    assert data["business_id"] == biz_id
    assert data["title"] == "Shop Monthly Rent"
    assert data["category"] == "Rent"
    assert Decimal(data["amount"]) == Decimal("15000.00")
    assert data["status"] == "active"
    assert data["is_active"] is True
    assert data["created_by_user_id"] == user_id


def test_create_expense_unauthenticated_and_non_member(client: TestClient) -> None:
    _, token_owner = _create_user_and_login(client, email="e_owner@example.com")
    _, token_other = _create_user_and_login(client, email="e_other@example.com")
    biz_id = _create_business(client, token_owner)

    assert (
        client.post(
            f"/api/v1/businesses/{biz_id}/expenses/",
            json={"title": "Test", "category": "Rent", "amount": "100.00"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            f"/api/v1/businesses/{biz_id}/expenses/",
            headers={"Authorization": f"Bearer {token_other}"},
            json={"title": "Test", "category": "Rent", "amount": "100.00"},
        ).status_code
        == 404
    )


@pytest.mark.parametrize("bad_amount", ["0", "-50.00"])
def test_reject_zero_or_negative_expense_amount(
    client: TestClient, bad_amount: str
) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)

    res = _create_expense(client, token, biz_id, amount=bad_amount)
    assert res["status"] == 422


def test_validate_expense_category_and_payment_method(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)

    # Blank category rejected
    assert _create_expense(client, token, biz_id, category="   ")["status"] == 422
    # Invalid payment method rejected
    assert (
        _create_expense(client, token, biz_id, payment_method="crypto")["status"]
        == 422
    )
    # Custom business-specific category allowed
    custom = _create_expense(
        client, token, biz_id, title="Zari Threads", category="Tailoring supplies"
    )
    assert custom["status"] == 201
    assert custom["data"]["category"] == "Tailoring supplies"


def test_list_search_filter_update_cancel_and_isolation(
    client: TestClient,
) -> None:
    _, token_a = _create_user_and_login(client, email="ea@example.com")
    _, token_b = _create_user_and_login(client, email="eb@example.com")
    biz_a = _create_business(client, token_a, name="Biz A")
    biz_b = _create_business(client, token_b, name="Biz B")

    now = datetime.now(timezone.utc)
    old = now - timedelta(days=20)

    e1 = _create_expense(
        client,
        token_a,
        biz_a,
        title="Electricity Bill",
        category="Electricity",
        amount="2500.00",
        vendor_name="BESCOM",
        expense_date=now.isoformat(),
    )["data"]
    e2 = _create_expense(
        client,
        token_a,
        biz_a,
        title="Packaging Boxes",
        category="Packaging",
        amount="1200.00",
        vendor_name="BoxCo",
        expense_date=old.isoformat(),
    )["data"]
    _create_expense(client, token_b, biz_b, title="Biz B Rent", amount="5000.00")

    # Search by vendor
    search = client.get(
        f"/api/v1/businesses/{biz_a}/expenses/?search=BESCOM",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert search.status_code == 200
    assert search.json()["total"] == 1

    # Filter by category & date range
    recent_start = (now - timedelta(days=2)).isoformat()
    filtered = client.get(
        f"/api/v1/businesses/{biz_a}/expenses/",
        params={"category": "electricity", "start_date": recent_start},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert filtered.json()["total"] == 1

    # Update expense
    upd = client.put(
        f"/api/v1/businesses/{biz_a}/expenses/{e1['id']}",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"amount": "2800.00"},
    )
    assert upd.status_code == 200
    assert Decimal(upd.json()["amount"]) == Decimal("2800.00")

    # Cross-business access blocked
    assert (
        client.get(
            f"/api/v1/businesses/{biz_a}/expenses/{e1['id']}",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )

    # Cancel e2 -> excluded from summary, preserved in DB, repeat cancel blocked
    cancel = client.delete(
        f"/api/v1/businesses/{biz_a}/expenses/{e2['id']}?reason=Duplicate+entry",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "cancelled"
    assert (
        client.delete(
            f"/api/v1/businesses/{biz_a}/expenses/{e2['id']}",
            headers={"Authorization": f"Bearer {token_a}"},
        ).status_code
        == 400
    )

    summary = client.get(
        f"/api/v1/businesses/{biz_a}/expenses/summary",
        headers={"Authorization": f"Bearer {token_a}"},
    ).json()
    assert summary["total_expenses_count"] == 1
    assert Decimal(summary["total_expense_amount"]) == Decimal("2800.00")


# ---------------------------------------------------------------------------
# Reports & Analytics Tests (16 - 40)
# ---------------------------------------------------------------------------


def _seed_business_transactions(client: TestClient, token: str, biz_id: int) -> dict:
    """Seed known deterministic products, customers, sales, payments, and expenses."""
    # Products
    p1 = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "product_name": "Silk Saree",
            "sku": "SS-01",
            "unit": "piece",
            "purchase_price": "1000.00",
            "selling_price": "1500.00",
            "current_stock": "10.000",
            "low_stock_threshold": "3.000",
        },
    ).json()
    p2 = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "product_name": "Organic Honey",
            "sku": "HN-01",
            "unit": "kg",
            "purchase_price": "200.00",
            "selling_price": "300.00",
            "current_stock": "2.000",
            "low_stock_threshold": "5.000",
        },
    ).json()
    p3 = client.post(
        f"/api/v1/businesses/{biz_id}/products/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "product_name": "Brass Diya",
            "sku": "BD-01",
            "unit": "piece",
            "purchase_price": "50.00",
            "selling_price": "100.00",
            "current_stock": "0.000",
            "low_stock_threshold": "2.000",
        },
    ).json()

    # Customers
    c1 = client.post(
        f"/api/v1/businesses/{biz_id}/customers/",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Asha Rao", "phone": "+91 9811111111"},
    ).json()
    c2 = client.post(
        f"/api/v1/businesses/{biz_id}/customers/",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Deepak Verma", "phone": "+91 9822222222"},
    ).json()

    now = datetime.now(timezone.utc)

    # Sale 1 (c1): 2 * 1500 = 3000 gross, 200 discount, 140 tax -> 2940 total, 2000 paid (UPI), 940 due, COGS = 2000
    s1 = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "customer_id": c1["id"],
            "items": [{"product_id": p1["id"], "quantity": "2.000"}],
            "discount_amount": "200.00",
            "tax_amount": "140.00",
            "amount_paid": "2000.00",
            "payment_method": "upi",
            "sale_date": now.isoformat(),
        },
    ).json()

    # Sale 2 (c1, repeat buyer): 1 * 300 = 300 gross, 0 discount, 0 tax -> 300 total, 300 paid (cash), COGS = 200
    s2 = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "customer_id": c1["id"],
            "items": [{"product_id": p2["id"], "quantity": "1.000"}],
            "amount_paid": "300.00",
            "payment_method": "cash",
            "sale_date": now.isoformat(),
        },
    ).json()

    # Sale 3 (cancelled, must be excluded from financial/dashboard/sales reports)
    s3 = client.post(
        f"/api/v1/businesses/{biz_id}/sales/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "customer_id": c2["id"],
            "items": [{"product_id": p1["id"], "quantity": "1.000"}],
            "amount_paid": "1500.00",
            "sale_date": now.isoformat(),
        },
    ).json()
    client.post(
        f"/api/v1/businesses/{biz_id}/sales/{s3['id']}/cancel",
        headers={"Authorization": f"Bearer {token}"},
        json={"reason": "Customer cancelled"},
    )

    # Expenses: 500 active + 1000 cancelled (cancelled must be excluded)
    _create_expense(
        client,
        token,
        biz_id,
        title="Packaging",
        category="Packaging",
        amount="500.00",
        expense_date=now.isoformat(),
    )
    cancelled_exp = _create_expense(
        client,
        token,
        biz_id,
        title="Cancelled Expense",
        category="Other",
        amount="1000.00",
        expense_date=now.isoformat(),
    )["data"]
    client.delete(
        f"/api/v1/businesses/{biz_id}/expenses/{cancelled_exp['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )

    return {"p1": p1, "p2": p2, "p3": p3, "c1": c1, "c2": c2, "s1": s1, "s2": s2}


def test_dashboard_and_financial_report_accuracy(client: TestClient) -> None:
    _, token = _create_user_and_login(client)
    biz_id = _create_business(client, token)
    _seed_business_transactions(client, token, biz_id)

    # Dashboard (defaults to current month)
    dash_resp = client.get(
        f"/api/v1/businesses/{biz_id}/reports/dashboard",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert dash_resp.status_code == 200
    d = dash_resp.json()

    # The live dashboard requests the current day separately from the monthly report.
    today_resp = client.get(
        f"/api/v1/businesses/{biz_id}/reports/dashboard",
        params={"period": "today"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert today_resp.status_code == 200
    today = today_resp.json()
    assert today["sales"]["completed_orders_count"] == 2
    assert Decimal(today["sales"]["total_sales_revenue"]) == Decimal("3240.00")
    assert Decimal(today["expenses"]["total_expenses"]) == Decimal("500.00")
    assert Decimal(today["profit"]["gross_profit"]) == Decimal("900.00")
    assert Decimal(today["payments"]["total_outstanding_customer_balances"]) == Decimal("940.00")

    # Sales: 2940 + 300 = 3240 revenue, 2 orders, 200 discount, 140 tax
    assert d["sales"]["completed_orders_count"] == 2
    assert Decimal(d["sales"]["total_sales_revenue"]) == Decimal("3240.00")
    assert Decimal(d["sales"]["total_discounts"]) == Decimal("200.00")
    assert Decimal(d["sales"]["total_tax_collected"]) == Decimal("140.00")

    # Payments: 2000 + 300 = 2300 collected, 940 outstanding, 1 partial, 1 paid
    assert Decimal(d["payments"]["total_amount_collected"]) == Decimal("2300.00")
    assert Decimal(d["payments"]["total_outstanding_customer_balances"]) == Decimal("940.00")
    assert d["payments"]["partially_paid_invoices_count"] == 1
    assert d["payments"]["fully_paid_invoices_count"] == 1

    # Expenses: 500 active (1000 cancelled excluded)
    assert Decimal(d["expenses"]["total_expenses"]) == Decimal("500.00")
    assert d["expenses"]["expenses_count"] == 1

    # Profit: Net sales = (3300 - 200) = 3100, COGS = 2200, Gross = 900, Operating = 900 - 500 = 400
    assert Decimal(d["profit"]["cost_of_goods_sold"]) == Decimal("2200.00")
    assert Decimal(d["profit"]["gross_profit"]) == Decimal("900.00")
    assert Decimal(d["profit"]["estimated_operating_profit"]) == Decimal("400.00")

    # Inventory: 3 active products, 2 low stock (p2=1<=5, p3=0<=2), 1 out-of-stock (p3)
    # Purchase value = 8*1000 + 1*200 + 0*50 = 8200.00
    assert d["inventory"]["total_active_products"] == 3
    assert d["inventory"]["low_stock_product_count"] == 2
    assert d["inventory"]["out_of_stock_product_count"] == 1
    assert Decimal(d["inventory"]["total_inventory_purchase_value"]) == Decimal("8200.00")

    # Customers: 2 active, 1 repeat (c1), 1 with outstanding balance (c1)
    assert d["customers"]["total_active_customers"] == 2
    assert d["customers"]["repeat_customers"] == 1
    assert d["customers"]["customers_with_outstanding_balances"] == 1

    # Financial report matches exact formulas
    fin = client.get(
        f"/api/v1/businesses/{biz_id}/reports/financial",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert Decimal(fin["gross_sales"]) == Decimal("3300.00")
    assert Decimal(fin["discounts"]) == Decimal("200.00")
    assert Decimal(fin["net_sales"]) == Decimal("3100.00")
    assert Decimal(fin["tax_collected"]) == Decimal("140.00")
    assert Decimal(fin["cost_of_goods_sold"]) == Decimal("2200.00")
    assert Decimal(fin["gross_profit"]) == Decimal("900.00")
    assert Decimal(fin["operating_expenses"]) == Decimal("500.00")
    assert Decimal(fin["estimated_operating_profit"]) == Decimal("400.00")
    assert Decimal(fin["total_payments_collected"]) == Decimal("2300.00")
    assert fin["cancelled_sales_count"] == 1
    assert fin["cancelled_expenses_count"] == 1


def test_sales_expense_inventory_customer_daily_monthly_and_isolation(
    client: TestClient,
) -> None:
    _, token_a = _create_user_and_login(client, email="ra@example.com")
    _, token_b = _create_user_and_login(client, email="rb@example.com")
    biz_a = _create_business(client, token_a, name="Biz A")
    biz_b = _create_business(client, token_b, name="Biz B")
    _seed_business_transactions(client, token_a, biz_a)

    # Sales analytics
    sa = client.get(
        f"/api/v1/businesses/{biz_a}/reports/sales",
        headers={"Authorization": f"Bearer {token_a}"},
    ).json()
    assert sa["total_completed_orders"] == 2
    assert len(sa["daily_sales_totals"]) == 1
    assert len(sa["monthly_sales_totals"]) == 1
    assert sa["top_selling_products"][0]["product_name"] == "Silk Saree"

    # Expense analytics
    ea = client.get(
        f"/api/v1/businesses/{biz_a}/reports/expenses",
        headers={"Authorization": f"Bearer {token_a}"},
    ).json()
    assert Decimal(ea["total_expenses"]) == Decimal("500.00")
    assert ea["expenses_by_category"][0]["category"] == "Packaging"
    assert Decimal(ea["expenses_by_category"][0]["percentage_of_total"]) == Decimal("100.00")

    # Inventory analytics (unit-separated stock_by_unit!)
    ia = client.get(
        f"/api/v1/businesses/{biz_a}/reports/inventory",
        headers={"Authorization": f"Bearer {token_a}"},
    ).json()
    units = {u["unit"]: Decimal(u["total_quantity"]) for u in ia["stock_by_unit"]}
    assert units["piece"] == Decimal("8.000")
    assert units["kg"] == Decimal("1.000")

    # Customer analytics
    ca = client.get(
        f"/api/v1/businesses/{biz_a}/reports/customers",
        headers={"Authorization": f"Bearer {token_a}"},
    ).json()
    assert ca["top_customers"][0]["customer_name"] == "Asha Rao"
    assert ca["repeat_customers"] == 1

    # Daily & Monthly reports
    daily = client.get(
        f"/api/v1/businesses/{biz_a}/reports/daily",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert daily.status_code == 200
    assert Decimal(daily.json()["estimated_operating_profit"]) == Decimal("400.00")

    monthly = client.get(
        f"/api/v1/businesses/{biz_a}/reports/monthly",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert monthly.status_code == 200
    assert Decimal(monthly.json()["total_sales"]) == Decimal("3240.00")

    # Empty period (Biz B has no data)
    empty_fin = client.get(
        f"/api/v1/businesses/{biz_b}/reports/financial",
        headers={"Authorization": f"Bearer {token_b}"},
    ).json()
    assert Decimal(empty_fin["net_sales"]) == Decimal("0.00")
    assert Decimal(empty_fin["gross_profit"]) == Decimal("0.00")

    # Cross-business report access blocked
    assert (
        client.get(
            f"/api/v1/businesses/{biz_a}/reports/dashboard",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )
