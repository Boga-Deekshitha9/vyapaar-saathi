from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.customer import Customer
from app.models.expense import Expense
from app.models.payment import Payment
from app.models.product import Product
from app.models.sale import Sale
from app.models.sale_item import SaleItem
from app.models.stock_movement import StockMovement
from app.schemas.expense import ExpenseCategoryBreakdown
from app.schemas.reports import (
    CustomerAnalyticsResponse,
    DailyReportResponse,
    DashboardCustomerInfo,
    DashboardExpenseInfo,
    DashboardInventoryInfo,
    DashboardPaymentInfo,
    DashboardProfitInfo,
    DashboardResponse,
    DashboardSalesInfo,
    ExpenseAnalyticsResponse,
    ExpenseCategoryAnalytics,
    FinancialReportResponse,
    InventoryAnalyticsResponse,
    MonthlyComparison,
    MonthlyReportResponse,
    PaymentMethodBreakdown,
    PaymentStatusBreakdown,
    PeriodExpensePoint,
    PeriodSalesPoint,
    ProductSalesMetric,
    ProductStockSnapshot,
    SalesAnalyticsResponse,
    StockMovementSummaryItem,
    UnitStockBreakdown,
)
from app.services.customer_service import get_customers_summary, get_top_customers
from app.services.inventory_service import (
    get_inventory_summary,
    get_low_stock_products,
)
from app.services.sale_service import _resolve_date_range

CENT = Decimal("0.01")
QTY_PREC = Decimal("0.001")


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _q3(value: Decimal) -> Decimal:
    return value.quantize(QTY_PREC, rounding=ROUND_HALF_UP)


def _resolve_report_window(
    period: str | None,
    start_date: datetime | None,
    end_date: datetime | None,
    default_current_month: bool = False,
) -> tuple[datetime | None, datetime | None]:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date cannot be after end_date",
        )
    if period is None and start_date is None and end_date is None and default_current_month:
        period = "this_month"
    return _resolve_date_range(period, start_date, end_date)


def _compute_financial_metrics(
    db: Session,
    business_id: int,
    start_dt: datetime | None,
    end_dt: datetime | None,
) -> dict[str, object]:
    """Single source of truth for financial metrics across dashboard, financial, daily, and monthly reports."""
    sales_stmt = (
        select(Sale)
        .options(selectinload(Sale.items))
        .where(Sale.business_id == business_id)
    )
    if start_dt is not None:
        sales_stmt = sales_stmt.where(Sale.sale_date >= start_dt)
    if end_dt is not None:
        sales_stmt = sales_stmt.where(Sale.sale_date <= end_dt)

    all_sales = list(db.execute(sales_stmt).scalars().all())
    completed_sales = [s for s in all_sales if s.sale_status == "completed"]
    cancelled_sales_count = sum(1 for s in all_sales if s.sale_status == "cancelled")

    gross_sales = Decimal("0.00")
    discounts = Decimal("0.00")
    tax_collected = Decimal("0.00")
    total_sales_revenue = Decimal("0.00")
    cogs = Decimal("0.00")

    for sale in completed_sales:
        gross_sales += Decimal(sale.subtotal)
        discounts += Decimal(sale.discount_amount)
        tax_collected += Decimal(sale.tax_amount)
        total_sales_revenue += Decimal(sale.total_amount)
        for item in sale.items:
            cogs += Decimal(item.purchase_price_at_sale) * Decimal(item.quantity)

    net_sales = _q2(gross_sales - discounts)
    gross_profit = _q2(net_sales - cogs)

    # Payments collected in period for completed sales (cash collection, not revenue)
    pay_stmt = (
        select(func.coalesce(func.sum(Payment.amount), 0))
        .join(Sale, Payment.sale_id == Sale.id)
        .where(
            Payment.business_id == business_id,
            Sale.business_id == business_id,
            Sale.sale_status == "completed",
        )
    )
    if start_dt is not None:
        pay_stmt = pay_stmt.where(Payment.payment_date >= start_dt)
    if end_dt is not None:
        pay_stmt = pay_stmt.where(Payment.payment_date <= end_dt)
    total_payments_collected = _q2(Decimal(db.execute(pay_stmt).scalar_one()))

    # Outstanding customer balances across completed sales
    bal_stmt = select(Sale).where(
        Sale.business_id == business_id,
        Sale.sale_status == "completed",
    )
    all_completed_for_bal = list(db.execute(bal_stmt).scalars().all())
    outstanding_balances = _q2(
        sum((Decimal(s.balance_due) for s in all_completed_for_bal), Decimal("0.00"))
    )
    period_pending_balances = _q2(
        sum((Decimal(s.balance_due) for s in completed_sales), Decimal("0.00"))
    )

    unpaid_count = sum(1 for s in completed_sales if s.payment_status == "unpaid")
    partial_count = sum(
        1 for s in completed_sales if s.payment_status == "partially_paid"
    )
    paid_count = sum(1 for s in completed_sales if s.payment_status == "paid")

    # Active expenses in period
    exp_stmt = select(Expense).where(Expense.business_id == business_id)
    if start_dt is not None:
        exp_stmt = exp_stmt.where(Expense.expense_date >= start_dt)
    if end_dt is not None:
        exp_stmt = exp_stmt.where(Expense.expense_date <= end_dt)
    all_expenses = list(db.execute(exp_stmt).scalars().all())
    active_expenses = [e for e in all_expenses if e.status == "active"]
    cancelled_expenses_count = sum(1 for e in all_expenses if e.status == "cancelled")

    operating_expenses = _q2(
        sum((Decimal(e.amount) for e in active_expenses), Decimal("0.00"))
    )
    cat_totals: dict[str, tuple[int, Decimal]] = {}
    for exp in active_expenses:
        cnt, amt = cat_totals.get(exp.category, (0, Decimal("0.00")))
        cat_totals[exp.category] = (cnt + 1, amt + Decimal(exp.amount))

    expense_by_category = sorted(
        [
            ExpenseCategoryBreakdown(
                category=cat, count=cnt, total_amount=_q2(amt)
            )
            for cat, (cnt, amt) in cat_totals.items()
        ],
        key=lambda x: x.total_amount,
        reverse=True,
    )

    operating_profit = _q2(gross_profit - operating_expenses)
    orders_count = len(completed_sales)
    avg_order = (
        _q2(total_sales_revenue / Decimal(orders_count))
        if orders_count > 0
        else Decimal("0.00")
    )

    return {
        "orders_count": orders_count,
        "gross_sales": _q2(gross_sales),
        "discounts": _q2(discounts),
        "net_sales": net_sales,
        "tax_collected": _q2(tax_collected),
        "total_sales_revenue": _q2(total_sales_revenue),
        "average_order_value": avg_order,
        "cogs": _q2(cogs),
        "gross_profit": gross_profit,
        "operating_expenses": operating_expenses,
        "expenses_count": len(active_expenses),
        "expense_by_category": expense_by_category,
        "operating_profit": operating_profit,
        "total_payments_collected": total_payments_collected,
        "outstanding_balances": outstanding_balances,
        "period_pending_balances": period_pending_balances,
        "unpaid_count": unpaid_count,
        "partial_count": partial_count,
        "paid_count": paid_count,
        "cancelled_sales_count": cancelled_sales_count,
        "cancelled_expenses_count": cancelled_expenses_count,
    }


def get_dashboard_overview(
    db: Session,
    business_id: int,
    period: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> DashboardResponse:
    """Return integrated dashboard overview defaulting to the current calendar month."""
    start_dt, end_dt = _resolve_report_window(
        period, start_date, end_date, default_current_month=True
    )
    assert start_dt is not None and end_dt is not None

    fin = _compute_financial_metrics(db, business_id, start_dt, end_dt)
    inv_summary = get_inventory_summary(db, business_id)
    cust_summary = get_customers_summary(
        db, business_id, start_date=start_dt, end_date=end_dt
    )

    return DashboardResponse(
        period_start=start_dt,
        period_end=end_dt,
        sales=DashboardSalesInfo(
            total_completed_sales=fin["total_sales_revenue"],  # type: ignore[arg-type]
            completed_orders_count=fin["orders_count"],  # type: ignore[arg-type]
            total_sales_revenue=fin["total_sales_revenue"],  # type: ignore[arg-type]
            average_order_value=fin["average_order_value"],  # type: ignore[arg-type]
            total_discounts=fin["discounts"],  # type: ignore[arg-type]
            total_tax_collected=fin["tax_collected"],  # type: ignore[arg-type]
        ),
        payments=DashboardPaymentInfo(
            total_amount_collected=fin["total_payments_collected"],  # type: ignore[arg-type]
            total_outstanding_customer_balances=fin["outstanding_balances"],  # type: ignore[arg-type]
            unpaid_invoices_count=fin["unpaid_count"],  # type: ignore[arg-type]
            partially_paid_invoices_count=fin["partial_count"],  # type: ignore[arg-type]
            fully_paid_invoices_count=fin["paid_count"],  # type: ignore[arg-type]
        ),
        expenses=DashboardExpenseInfo(
            total_expenses=fin["operating_expenses"],  # type: ignore[arg-type]
            expenses_count=fin["expenses_count"],  # type: ignore[arg-type]
            by_category=fin["expense_by_category"],  # type: ignore[arg-type]
        ),
        profit=DashboardProfitInfo(
            cost_of_goods_sold=fin["cogs"],  # type: ignore[arg-type]
            gross_profit=fin["gross_profit"],  # type: ignore[arg-type]
            total_operating_expenses=fin["operating_expenses"],  # type: ignore[arg-type]
            estimated_operating_profit=fin["operating_profit"],  # type: ignore[arg-type]
        ),
        inventory=DashboardInventoryInfo(
            total_active_products=inv_summary.total_active_products,
            low_stock_product_count=inv_summary.low_stock_products,
            out_of_stock_product_count=inv_summary.zero_stock_products,
            total_inventory_purchase_value=inv_summary.total_inventory_purchase_value,
        ),
        customers=DashboardCustomerInfo(
            total_active_customers=cust_summary.total_active_customers,
            new_customers_in_period=cust_summary.new_customers,
            repeat_customers=cust_summary.repeat_customers,
            customers_with_outstanding_balances=cust_summary.customers_with_outstanding_balances,
        ),
    )


def get_financial_report(
    db: Session,
    business_id: int,
    period: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> FinancialReportResponse:
    """Return detailed P&L financial report using consistent Decimal definitions."""
    start_dt, end_dt = _resolve_report_window(period, start_date, end_date)
    fin = _compute_financial_metrics(db, business_id, start_dt, end_dt)

    return FinancialReportResponse(
        period_start=start_dt,
        period_end=end_dt,
        gross_sales=fin["gross_sales"],  # type: ignore[arg-type]
        discounts=fin["discounts"],  # type: ignore[arg-type]
        net_sales=fin["net_sales"],  # type: ignore[arg-type]
        tax_collected=fin["tax_collected"],  # type: ignore[arg-type]
        total_sales_revenue=fin["total_sales_revenue"],  # type: ignore[arg-type]
        cost_of_goods_sold=fin["cogs"],  # type: ignore[arg-type]
        gross_profit=fin["gross_profit"],  # type: ignore[arg-type]
        operating_expenses=fin["operating_expenses"],  # type: ignore[arg-type]
        estimated_operating_profit=fin["operating_profit"],  # type: ignore[arg-type]
        total_payments_collected=fin["total_payments_collected"],  # type: ignore[arg-type]
        outstanding_customer_balances=fin["outstanding_balances"],  # type: ignore[arg-type]
        cancelled_sales_count=fin["cancelled_sales_count"],  # type: ignore[arg-type]
        cancelled_expenses_count=fin["cancelled_expenses_count"],  # type: ignore[arg-type]
    )


def get_sales_analytics(
    db: Session,
    business_id: int,
    period: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    payment_status: str | None = None,
    product_id: int | None = None,
    customer_id: int | None = None,
) -> SalesAnalyticsResponse:
    """Compute sales analytics, time-series trends, payment breakdowns, and product rankings."""
    start_dt, end_dt = _resolve_report_window(period, start_date, end_date)

    stmt = (
        select(Sale)
        .options(selectinload(Sale.items), selectinload(Sale.payments))
        .where(
            Sale.business_id == business_id,
            Sale.sale_status == "completed",
        )
    )
    if start_dt is not None:
        stmt = stmt.where(Sale.sale_date >= start_dt)
    if end_dt is not None:
        stmt = stmt.where(Sale.sale_date <= end_dt)
    if payment_status:
        stmt = stmt.where(Sale.payment_status == payment_status.strip().lower())
    if customer_id is not None:
        stmt = stmt.where(Sale.customer_id == customer_id)

    sales = list(db.execute(stmt).scalars().all())
    if product_id is not None:
        sales = [s for s in sales if any(i.product_id == product_id for i in s.items)]

    total_sales = Decimal("0.00")
    daily_map: dict[str, list[Decimal]] = {}
    weekly_map: dict[str, list[Decimal]] = {}
    monthly_map: dict[str, list[Decimal]] = {}
    status_map: dict[str, tuple[int, Decimal]] = {}
    method_map: dict[str, tuple[int, Decimal]] = {}
    prod_map: dict[int, dict[str, object]] = {}

    for sale in sales:
        amt = Decimal(sale.total_amount)
        net = amt - Decimal(sale.tax_amount)
        total_sales += amt

        day_key = sale.sale_date.strftime("%Y-%m-%d")
        iso = sale.sale_date.isocalendar()
        week_key = f"{iso.year}-W{iso.week:02d}"
        month_key = sale.sale_date.strftime("%Y-%m")

        for bucket_map, key in (
            (daily_map, day_key),
            (weekly_map, week_key),
            (monthly_map, month_key),
        ):
            bucket_map.setdefault(key, []).append(amt)

        sc, sa = status_map.get(sale.payment_status, (0, Decimal("0.00")))
        status_map[sale.payment_status] = (sc + 1, sa + amt)

        for pay in sale.payments:
            mc, ma = method_map.get(pay.payment_method, (0, Decimal("0.00")))
            method_map[pay.payment_method] = (mc + 1, ma + Decimal(pay.amount))

        for item in sale.items:
            if product_id is not None and item.product_id != product_id:
                continue
            pb = prod_map.setdefault(
                item.product_id,
                {
                    "name": item.product_name_snapshot or f"Product #{item.product_id}",
                    "qty": Decimal("0.000"),
                    "rev": Decimal("0.00"),
                    "cogs": Decimal("0.00"),
                },
            )
            item_rev = Decimal(item.line_total) - Decimal(item.tax_amount)
            item_cogs = Decimal(item.purchase_price_at_sale) * Decimal(item.quantity)
            pb["qty"] = Decimal(pb["qty"]) + Decimal(item.quantity)  # type: ignore[arg-type]
            pb["rev"] = Decimal(pb["rev"]) + item_rev  # type: ignore[arg-type]
            pb["cogs"] = Decimal(pb["cogs"]) + item_cogs  # type: ignore[arg-type]

    orders_count = len(sales)
    avg_order = (
        _q2(total_sales / Decimal(orders_count))
        if orders_count > 0
        else Decimal("0.00")
    )

    def _build_series(m: dict[str, list[Decimal]]) -> list[PeriodSalesPoint]:
        return [
            PeriodSalesPoint(
                period=k,
                orders_count=len(vals),
                total_sales=_q2(sum(vals, Decimal("0.00"))),
                net_sales=_q2(sum(vals, Decimal("0.00"))),
            )
            for k, vals in sorted(m.items())
        ]

    prod_metrics = [
        ProductSalesMetric(
            product_id=pid,
            product_name=str(b["name"]),
            quantity_sold=_q3(Decimal(b["qty"])),  # type: ignore[arg-type]
            revenue=_q2(Decimal(b["rev"])),  # type: ignore[arg-type]
            cost_of_goods_sold=_q2(Decimal(b["cogs"])),  # type: ignore[arg-type]
            gross_profit=_q2(Decimal(b["rev"]) - Decimal(b["cogs"])),  # type: ignore[arg-type]
        )
        for pid, b in prod_map.items()
    ]
    top_selling = sorted(prod_metrics, key=lambda x: x.revenue, reverse=True)
    lowest_selling = sorted(prod_metrics, key=lambda x: x.revenue)

    return SalesAnalyticsResponse(
        total_sales=_q2(total_sales),
        total_completed_orders=orders_count,
        average_order_value=avg_order,
        daily_sales_totals=_build_series(daily_map),
        weekly_sales_totals=_build_series(weekly_map),
        monthly_sales_totals=_build_series(monthly_map),
        sales_by_payment_status=[
            PaymentStatusBreakdown(
                payment_status=st, count=c, total_amount=_q2(a)
            )
            for st, (c, a) in sorted(status_map.items())
        ],
        sales_by_payment_method=[
            PaymentMethodBreakdown(
                payment_method=pm, count=c, total_amount=_q2(a)
            )
            for pm, (c, a) in sorted(method_map.items())
        ],
        sales_by_product=top_selling,
        top_selling_products=top_selling[:10],
        lowest_selling_products=lowest_selling[:10],
    )


def get_expense_analytics(
    db: Session,
    business_id: int,
    period: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    category: str | None = None,
) -> ExpenseAnalyticsResponse:
    """Compute expense trends, category percentages, and top expense categories."""
    start_dt, end_dt = _resolve_report_window(period, start_date, end_date)

    stmt = select(Expense).where(
        Expense.business_id == business_id,
        Expense.status == "active",
    )
    if start_dt is not None:
        stmt = stmt.where(Expense.expense_date >= start_dt)
    if end_dt is not None:
        stmt = stmt.where(Expense.expense_date <= end_dt)
    if category and category.strip():
        stmt = stmt.where(func.lower(Expense.category) == category.strip().lower())

    expenses = list(db.execute(stmt).scalars().all())
    total_amount = _q2(sum((Decimal(e.amount) for e in expenses), Decimal("0.00")))

    daily_map: dict[str, list[Decimal]] = {}
    weekly_map: dict[str, list[Decimal]] = {}
    monthly_map: dict[str, list[Decimal]] = {}
    cat_map: dict[str, list[Decimal]] = {}

    for exp in expenses:
        amt = Decimal(exp.amount)
        day_key = exp.expense_date.strftime("%Y-%m-%d")
        iso = exp.expense_date.isocalendar()
        week_key = f"{iso.year}-W{iso.week:02d}"
        month_key = exp.expense_date.strftime("%Y-%m")

        daily_map.setdefault(day_key, []).append(amt)
        weekly_map.setdefault(week_key, []).append(amt)
        monthly_map.setdefault(month_key, []).append(amt)
        cat_map.setdefault(exp.category, []).append(amt)

    def _series(m: dict[str, list[Decimal]]) -> list[PeriodExpensePoint]:
        return [
            PeriodExpensePoint(
                period=k, count=len(v), total_amount=_q2(sum(v, Decimal("0.00")))
            )
            for k, v in sorted(m.items())
        ]

    by_cat: list[ExpenseCategoryAnalytics] = []
    for cat, vals in cat_map.items():
        cat_sum = _q2(sum(vals, Decimal("0.00")))
        pct = (
            _q2((cat_sum / total_amount) * Decimal("100"))
            if total_amount > Decimal("0.00")
            else Decimal("0.00")
        )
        by_cat.append(
            ExpenseCategoryAnalytics(
                category=cat,
                count=len(vals),
                total_amount=cat_sum,
                percentage_of_total=pct,
            )
        )
    by_cat.sort(key=lambda x: x.total_amount, reverse=True)

    return ExpenseAnalyticsResponse(
        total_expenses=total_amount,
        expenses_count=len(expenses),
        daily_expense_totals=_series(daily_map),
        weekly_expense_totals=_series(weekly_map),
        monthly_expense_totals=_series(monthly_map),
        expenses_by_category=by_cat,
        highest_expense_categories=by_cat[:5],
    )


def get_inventory_analytics(
    db: Session,
    business_id: int,
) -> InventoryAnalyticsResponse:
    """Return unit-aware inventory analytics, product profit performance, and movement summary."""
    products = list(
        db.execute(
            select(Product).where(
                Product.business_id == business_id,
                Product.is_active.is_(True),
            )
        )
        .scalars()
        .all()
    )

    unit_map: dict[str, tuple[int, Decimal]] = {}
    stock_items: list[ProductStockSnapshot] = []
    total_purchase_val = Decimal("0.00")

    for p in products:
        qty = Decimal(p.current_stock)
        pval = _q2(Decimal(p.purchase_price) * qty)
        total_purchase_val += pval

        uc, uq = unit_map.get(p.unit, (0, Decimal("0.000")))
        unit_map[p.unit] = (uc + 1, uq + qty)

        stock_items.append(
            ProductStockSnapshot(
                product_id=p.id,
                product_name=p.product_name,
                category=p.category,
                unit=p.unit,
                current_stock=_q3(qty),
                low_stock_threshold=_q3(Decimal(p.low_stock_threshold)),
                purchase_value=pval,
            )
        )

    stock_by_unit = [
        UnitStockBreakdown(
            unit=u, product_count=cnt, total_quantity=_q3(qty)
        )
        for u, (cnt, qty) in sorted(unit_map.items())
    ]

    low_stock = get_low_stock_products(db, business_id, out_of_stock_only=False)
    out_of_stock = [item for item in low_stock if item.is_out_of_stock]

    sales_analytics = get_sales_analytics(db, business_id)
    top_by_qty = sorted(
        sales_analytics.sales_by_product,
        key=lambda x: x.quantity_sold,
        reverse=True,
    )[:10]

    mov_rows = db.execute(
        select(
            StockMovement.movement_type,
            func.count(StockMovement.id),
            func.coalesce(func.sum(StockMovement.quantity), 0),
        )
        .where(StockMovement.business_id == business_id)
        .group_by(StockMovement.movement_type)
    ).all()
    movement_summary = [
        StockMovementSummaryItem(
            movement_type=row[0],
            count=int(row[1]),
            total_quantity=_q3(Decimal(row[2])),
        )
        for row in mov_rows
    ]

    return InventoryAnalyticsResponse(
        total_active_products=len(products),
        stock_by_unit=stock_by_unit,
        current_stock_items=stock_items,
        low_stock_products=low_stock,
        out_of_stock_products=out_of_stock,
        inventory_purchase_value=_q2(total_purchase_val),
        top_selling_products_by_quantity=top_by_qty,
        product_performance=sales_analytics.sales_by_product,
        stock_movement_summary=movement_summary,
    )


def get_customer_analytics(
    db: Session,
    business_id: int,
    period: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> CustomerAnalyticsResponse:
    """Return customer analytics reusing customer_service calculations."""
    start_dt, end_dt = _resolve_report_window(period, start_date, end_date)
    summary = get_customers_summary(
        db, business_id, start_date=start_dt, end_date=end_dt
    )
    top_items, _ = get_top_customers(
        db, business_id, skip=0, limit=10, start_date=start_dt, end_date=end_dt
    )

    completed_sales = list(
        db.execute(
            select(Sale).where(
                Sale.business_id == business_id,
                Sale.customer_id.is_not(None),
                Sale.sale_status == "completed",
            )
        )
        .scalars()
        .all()
    )
    total_orders = len(completed_sales)
    total_value = sum(
        (Decimal(s.total_amount) for s in completed_sales), Decimal("0.00")
    )
    buying_customers = summary.customers_with_completed_purchases
    freq = (
        _q2(Decimal(total_orders) / Decimal(buying_customers))
        if buying_customers > 0
        else Decimal("0.00")
    )
    avg_val = (
        _q2(total_value / Decimal(buying_customers))
        if buying_customers > 0
        else Decimal("0.00")
    )

    return CustomerAnalyticsResponse(
        total_active_customers=summary.total_active_customers,
        new_customers=summary.new_customers,
        repeat_customers=summary.repeat_customers,
        top_customers=top_items,
        customers_with_outstanding_balances=summary.customers_with_outstanding_balances,
        customer_purchase_frequency=freq,
        average_purchase_value_per_customer=avg_val,
    )


def get_daily_report(
    db: Session,
    business_id: int,
    target_date: date | None = None,
) -> DailyReportResponse:
    """Return financial summary for a single calendar day (defaults to today UTC)."""
    day = target_date or datetime.now(timezone.utc).date()
    start_dt = datetime.combine(day, time.min, tzinfo=timezone.utc)
    end_dt = datetime.combine(day, time.max, tzinfo=timezone.utc)
    fin = _compute_financial_metrics(db, business_id, start_dt, end_dt)

    return DailyReportResponse(
        report_date=day,
        sales_count=fin["orders_count"],  # type: ignore[arg-type]
        sales_revenue=fin["total_sales_revenue"],  # type: ignore[arg-type]
        amount_collected=fin["total_payments_collected"],  # type: ignore[arg-type]
        pending_customer_balances=fin["period_pending_balances"],  # type: ignore[arg-type]
        cost_of_goods_sold=fin["cogs"],  # type: ignore[arg-type]
        gross_profit=fin["gross_profit"],  # type: ignore[arg-type]
        expenses=fin["operating_expenses"],  # type: ignore[arg-type]
        estimated_operating_profit=fin["operating_profit"],  # type: ignore[arg-type]
    )


def get_monthly_report(
    db: Session,
    business_id: int,
    year: int | None = None,
    month: int | None = None,
) -> MonthlyReportResponse:
    """Return monthly financial summary with previous-month comparison if data exists."""
    now = datetime.now(timezone.utc)
    y = year or now.year
    m = month or now.month
    _, last_day = monthrange(y, m)
    start_dt = datetime(y, m, 1, 0, 0, 0, tzinfo=timezone.utc)
    end_dt = datetime(y, m, last_day, 23, 59, 59, 999999, tzinfo=timezone.utc)

    fin = _compute_financial_metrics(db, business_id, start_dt, end_dt)

    prev_y, prev_m = (y - 1, 12) if m == 1 else (y, m - 1)
    _, prev_last = monthrange(prev_y, prev_m)
    prev_start = datetime(prev_y, prev_m, 1, 0, 0, 0, tzinfo=timezone.utc)
    prev_end = datetime(prev_y, prev_m, prev_last, 23, 59, 59, 999999, tzinfo=timezone.utc)
    prev_fin = _compute_financial_metrics(db, business_id, prev_start, prev_end)

    has_prev_data = (
        int(prev_fin["orders_count"]) > 0  # type: ignore[arg-type]
        or int(prev_fin["expenses_count"]) > 0  # type: ignore[arg-type]
    )
    comparison = (
        MonthlyComparison(
            previous_year=prev_y,
            previous_month=prev_m,
            previous_total_sales=prev_fin["total_sales_revenue"],  # type: ignore[arg-type]
            previous_gross_profit=prev_fin["gross_profit"],  # type: ignore[arg-type]
            previous_operating_profit=prev_fin["operating_profit"],  # type: ignore[arg-type]
            sales_change_amount=_q2(
                Decimal(fin["total_sales_revenue"])  # type: ignore[arg-type]
                - Decimal(prev_fin["total_sales_revenue"])  # type: ignore[arg-type]
            ),
        )
        if has_prev_data
        else None
    )

    return MonthlyReportResponse(
        year=y,
        month=m,
        total_sales=fin["total_sales_revenue"],  # type: ignore[arg-type]
        sales_count=fin["orders_count"],  # type: ignore[arg-type]
        discounts=fin["discounts"],  # type: ignore[arg-type]
        amount_collected=fin["total_payments_collected"],  # type: ignore[arg-type]
        pending_balances=fin["period_pending_balances"],  # type: ignore[arg-type]
        cost_of_goods_sold=fin["cogs"],  # type: ignore[arg-type]
        gross_profit=fin["gross_profit"],  # type: ignore[arg-type]
        expenses_by_category=fin["expense_by_category"],  # type: ignore[arg-type]
        total_expenses=fin["operating_expenses"],  # type: ignore[arg-type]
        estimated_operating_profit=fin["operating_profit"],  # type: ignore[arg-type]
        previous_month_comparison=comparison,
    )
