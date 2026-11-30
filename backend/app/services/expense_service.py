from __future__ import annotations

from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.expense import Expense
from app.models.user import User
from app.schemas.expense import (
    ExpenseCategoryBreakdown,
    ExpenseCreate,
    ExpensePeriodTotal,
    ExpenseSummaryResponse,
    ExpenseUpdate,
)
from app.services.sale_service import _resolve_date_range

CENT = Decimal("0.01")


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def create_expense(
    db: Session,
    business_id: int,
    current_user: User,
    payload: ExpenseCreate,
) -> Expense:
    """Create an active expense scoped to business_id."""
    expense = Expense(
        business_id=business_id,
        title=payload.title,
        category=payload.category,
        description=payload.description,
        amount=payload.amount,
        expense_date=payload.expense_date or datetime.now(timezone.utc),
        payment_method=payload.payment_method,
        vendor_name=payload.vendor_name,
        reference_number=payload.reference_number,
        receipt_url=payload.receipt_url,
        notes=payload.notes,
        status="active",
        is_active=True,
        created_by_user_id=current_user.id,
        updated_by_user_id=current_user.id,
    )
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


def get_expense_for_business(
    db: Session,
    business_id: int,
    expense_id: int,
) -> Expense:
    """Fetch an expense strictly scoped to business_id."""
    stmt = select(Expense).where(
        Expense.id == expense_id,
        Expense.business_id == business_id,
    )
    expense = db.execute(stmt).scalar_one_or_none()
    if expense is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expense not found",
        )
    return expense


def list_expenses(
    db: Session,
    business_id: int,
    skip: int = 0,
    limit: int = 50,
    search: str | None = None,
    category: str | None = None,
    payment_method: str | None = None,
    status_filter: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    sort_by: str = "newest",
) -> tuple[list[Expense], int]:
    """List business expenses with search, filters, sorting, and pagination."""
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date cannot be after end_date",
        )

    base_stmt = select(Expense).where(Expense.business_id == business_id)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        base_stmt = base_stmt.where(
            or_(
                Expense.title.ilike(pattern),
                Expense.vendor_name.ilike(pattern),
            )
        )
    if category and category.strip():
        base_stmt = base_stmt.where(
            func.lower(Expense.category) == category.strip().lower()
        )
    if payment_method and payment_method.strip():
        base_stmt = base_stmt.where(
            func.lower(Expense.payment_method) == payment_method.strip().lower()
        )
    if status_filter and status_filter.strip():
        base_stmt = base_stmt.where(
            Expense.status == status_filter.strip().lower()
        )
    if start_date is not None:
        base_stmt = base_stmt.where(Expense.expense_date >= start_date)
    if end_date is not None:
        base_stmt = base_stmt.where(Expense.expense_date <= end_date)

    total = int(
        db.execute(
            select(func.count()).select_from(base_stmt.subquery())
        ).scalar_one()
    )

    if sort_by == "oldest":
        order_clauses = (Expense.expense_date.asc(), Expense.id.asc())
    elif sort_by == "amount_desc":
        order_clauses = (Expense.amount.desc(), Expense.id.desc())
    elif sort_by == "amount_asc":
        order_clauses = (Expense.amount.asc(), Expense.id.asc())
    else:
        order_clauses = (Expense.expense_date.desc(), Expense.id.desc())

    items = list(
        db.execute(
            base_stmt.order_by(*order_clauses).offset(skip).limit(limit)
        )
        .scalars()
        .all()
    )
    return items, total


def update_expense(
    db: Session,
    business_id: int,
    expense_id: int,
    current_user: User,
    payload: ExpenseUpdate,
) -> Expense:
    """Update allowed fields on an active expense."""
    expense = get_expense_for_business(db, business_id, expense_id)
    if expense.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cancelled expenses cannot be modified",
        )

    updates = payload.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        if value is not None or field_name in {
            "description",
            "vendor_name",
            "reference_number",
            "receipt_url",
            "notes",
        }:
            setattr(expense, field_name, value)

    expense.updated_by_user_id = current_user.id
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


def cancel_expense(
    db: Session,
    business_id: int,
    expense_id: int,
    current_user: User,
    reason: str | None = None,
) -> Expense:
    """Soft-cancel an expense while preserving audit history."""
    expense = get_expense_for_business(db, business_id, expense_id)
    if expense.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Expense is already cancelled",
        )

    expense.status = "cancelled"
    expense.is_active = False
    expense.cancelled_at = datetime.now(timezone.utc)
    expense.cancellation_reason = (reason.strip() if reason else None) or "Cancelled"
    expense.updated_by_user_id = current_user.id
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


def get_expense_summary(
    db: Session,
    business_id: int,
    period: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> ExpenseSummaryResponse:
    """Compute expense totals, category breakdown, and daily/monthly series (excluding cancelled)."""
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date cannot be after end_date",
        )
    resolved_start, resolved_end = _resolve_date_range(
        period, start_date, end_date
    )

    stmt = select(Expense).where(
        Expense.business_id == business_id,
        Expense.status == "active",
    )
    if resolved_start is not None:
        stmt = stmt.where(Expense.expense_date >= resolved_start)
    if resolved_end is not None:
        stmt = stmt.where(Expense.expense_date <= resolved_end)

    expenses = list(db.execute(stmt).scalars().all())
    if not expenses:
        return ExpenseSummaryResponse(
            total_expense_amount=Decimal("0.00"),
            total_expenses_count=0,
            highest_expense=Decimal("0.00"),
            average_expense_amount=Decimal("0.00"),
            by_category=[],
            daily_totals=[],
            monthly_totals=[],
        )

    total_amount = Decimal("0.00")
    highest = Decimal("0.00")
    cat_map: dict[str, list[Decimal]] = {}
    daily_map: dict[str, list[Decimal]] = {}
    monthly_map: dict[str, list[Decimal]] = {}

    for exp in expenses:
        amt = Decimal(exp.amount)
        total_amount += amt
        if amt > highest:
            highest = amt

        cat_map.setdefault(exp.category, []).append(amt)
        day_key = exp.expense_date.strftime("%Y-%m-%d")
        month_key = exp.expense_date.strftime("%Y-%m")
        daily_map.setdefault(day_key, []).append(amt)
        monthly_map.setdefault(month_key, []).append(amt)

    count = len(expenses)
    avg = _q2(total_amount / Decimal(count))

    by_category = sorted(
        [
            ExpenseCategoryBreakdown(
                category=cat,
                count=len(vals),
                total_amount=_q2(sum(vals, Decimal("0.00"))),
            )
            for cat, vals in cat_map.items()
        ],
        key=lambda x: x.total_amount,
        reverse=True,
    )
    daily_totals = [
        ExpensePeriodTotal(
            period=day,
            count=len(vals),
            total_amount=_q2(sum(vals, Decimal("0.00"))),
        )
        for day, vals in sorted(daily_map.items())
    ]
    monthly_totals = [
        ExpensePeriodTotal(
            period=month,
            count=len(vals),
            total_amount=_q2(sum(vals, Decimal("0.00"))),
        )
        for month, vals in sorted(monthly_map.items())
    ]

    return ExpenseSummaryResponse(
        total_expense_amount=_q2(total_amount),
        total_expenses_count=count,
        highest_expense=_q2(highest),
        average_expense_amount=avg,
        by_category=by_category,
        daily_totals=daily_totals,
        monthly_totals=monthly_totals,
    )
