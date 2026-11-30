from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_business_member_context
from app.database.connection import get_db
from app.models.business import Business
from app.models.business_member import BusinessMember
from app.schemas.reports import (
    CustomerAnalyticsResponse,
    DailyReportResponse,
    DashboardResponse,
    ExpenseAnalyticsResponse,
    FinancialReportResponse,
    InventoryAnalyticsResponse,
    MonthlyReportResponse,
    SalesAnalyticsResponse,
)
from app.services.report_service import (
    get_customer_analytics,
    get_daily_report,
    get_dashboard_overview,
    get_expense_analytics,
    get_financial_report,
    get_inventory_analytics,
    get_monthly_report,
    get_sales_analytics,
)

router = APIRouter(
    prefix="/businesses/{business_id}/reports",
    tags=["Reports & Analytics"],
)


@router.get(
    "/dashboard",
    response_model=DashboardResponse,
    status_code=status.HTTP_200_OK,
    summary="Get business dashboard overview",
    description=(
        "Returns integrated sales, payment, expense, profit, inventory, and "
        "customer metrics. Defaults to the current calendar month."
    ),
)
def read_dashboard(
    period: str | None = Query(default=None, pattern="^(today|this_week|this_month)$"),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> DashboardResponse:
    business, _ = context
    return get_dashboard_overview(db, business.id, period, start_date, end_date)


@router.get(
    "/financial",
    response_model=FinancialReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Get financial P&L report",
    description=(
        "Returns Gross Sales, Discounts, Net Sales (excluding separately reported "
        "tax), COGS (historical purchase_price_at_sale), Gross Profit, Operating "
        "Expenses, Estimated Operating Profit, Collections, and Receivables."
    ),
)
def read_financial_report(
    period: str | None = Query(default=None, pattern="^(today|this_week|this_month)$"),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> FinancialReportResponse:
    business, _ = context
    return get_financial_report(db, business.id, period, start_date, end_date)


@router.get(
    "/sales",
    response_model=SalesAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get sales analytics",
    description=(
        "Returns completed sales totals, daily/weekly/monthly trends, payment "
        "status/method breakdowns, and product rankings."
    ),
)
def read_sales_analytics(
    period: str | None = Query(default=None, pattern="^(today|this_week|this_month)$"),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    payment_status: str | None = Query(
        default=None, pattern="^(unpaid|partially_paid|paid)$"
    ),
    product_id: int | None = Query(default=None),
    customer_id: int | None = Query(default=None),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> SalesAnalyticsResponse:
    business, _ = context
    return get_sales_analytics(
        db,
        business.id,
        period=period,
        start_date=start_date,
        end_date=end_date,
        payment_status=payment_status,
        product_id=product_id,
        customer_id=customer_id,
    )


@router.get(
    "/expenses",
    response_model=ExpenseAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get expense analytics",
    description=(
        "Returns active expense totals, daily/weekly/monthly trends, category "
        "percentages, and highest expense categories."
    ),
)
def read_expense_analytics(
    period: str | None = Query(default=None, pattern="^(today|this_week|this_month)$"),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    category: str | None = Query(default=None),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> ExpenseAnalyticsResponse:
    business, _ = context
    return get_expense_analytics(
        db,
        business.id,
        period=period,
        start_date=start_date,
        end_date=end_date,
        category=category,
    )


@router.get(
    "/inventory",
    response_model=InventoryAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get product and inventory analytics",
    description=(
        "Returns unit-separated stock breakdowns, low/out-of-stock products, "
        "inventory purchase valuation, product revenue/gross profit, and stock movements."
    ),
)
def read_inventory_analytics(
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> InventoryAnalyticsResponse:
    business, _ = context
    return get_inventory_analytics(db, business.id)


@router.get(
    "/customers",
    response_model=CustomerAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get customer analytics",
    description=(
        "Returns active/new/repeat customer counts, top customers, outstanding "
        "balance counts, purchase frequency, and average purchase value."
    ),
)
def read_customer_analytics(
    period: str | None = Query(default=None, pattern="^(today|this_week|this_month)$"),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> CustomerAnalyticsResponse:
    business, _ = context
    return get_customer_analytics(
        db, business.id, period=period, start_date=start_date, end_date=end_date
    )


@router.get(
    "/daily",
    response_model=DailyReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Get daily financial report",
    description="Returns sales, collections, COGS, gross profit, expenses, and operating profit for a single day.",
)
def read_daily_report(
    target_date: date | None = Query(default=None),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> DailyReportResponse:
    business, _ = context
    return get_daily_report(db, business.id, target_date=target_date)


@router.get(
    "/monthly",
    response_model=MonthlyReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Get monthly financial report",
    description=(
        "Returns monthly sales, discounts, collections, COGS, gross profit, "
        "expenses by category, operating profit, and previous-month comparison."
    ),
)
def read_monthly_report(
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> MonthlyReportResponse:
    business, _ = context
    return get_monthly_report(db, business.id, year=year, month=month)
