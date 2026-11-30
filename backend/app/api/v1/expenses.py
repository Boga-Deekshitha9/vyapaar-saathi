from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_business_member_context,
    get_current_user,
    require_business_editor,
)
from app.database.connection import get_db
from app.models.business import Business
from app.models.business_member import BusinessMember
from app.models.user import User
from app.schemas.expense import (
    ExpenseCreate,
    ExpenseListResponse,
    ExpenseResponse,
    ExpenseSummaryResponse,
    ExpenseUpdate,
)
from app.services.expense_service import (
    cancel_expense,
    create_expense,
    get_expense_for_business,
    get_expense_summary,
    list_expenses,
    update_expense,
)

router = APIRouter(
    prefix="/businesses/{business_id}/expenses",
    tags=["Expenses"],
)


@router.post(
    "/",
    response_model=ExpenseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new expense",
    description=(
        "Records a new active business expense with Decimal amount, category, "
        "payment method, and user audit trail."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to create expenses"},
        404: {"description": "Business not found or user is not a member"},
        422: {"description": "Validation error"},
    },
)
def create_business_expense(
    payload: ExpenseCreate,
    business: Business = Depends(require_business_editor),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExpenseResponse:
    expense = create_expense(db, business.id, current_user, payload)
    return ExpenseResponse.model_validate(expense)


@router.get(
    "/",
    response_model=ExpenseListResponse,
    status_code=status.HTTP_200_OK,
    summary="List business expenses",
    description=(
        "Returns paginated expenses for the business with search, category, "
        "payment method, status, date range filters, and sorting."
    ),
    responses={
        400: {"description": "Invalid date range"},
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business not found or user is not a member"},
    },
)
def list_business_expenses(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    search: str | None = Query(
        default=None, description="Search by expense title or vendor name"
    ),
    category: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    status_filter: str | None = Query(
        default=None, alias="status", pattern="^(active|cancelled)$"
    ),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    sort_by: str = Query(
        default="newest",
        pattern="^(newest|oldest|amount_desc|amount_asc)$",
    ),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> ExpenseListResponse:
    business, _ = context
    items, total = list_expenses(
        db,
        business_id=business.id,
        skip=skip,
        limit=limit,
        search=search,
        category=category,
        payment_method=payment_method,
        status_filter=status_filter,
        start_date=start_date,
        end_date=end_date,
        sort_by=sort_by,
    )
    return ExpenseListResponse(
        items=[ExpenseResponse.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/summary",
    response_model=ExpenseSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get expense summary",
    description=(
        "Returns active expense totals, category breakdown, highest/average "
        "expense, and daily/monthly series for the selected period."
    ),
    responses={
        400: {"description": "Invalid period or date range"},
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business not found or user is not a member"},
    },
)
def read_expense_summary(
    period: str | None = Query(
        default=None,
        description="Preset period: 'today', 'this_week', or 'this_month'",
    ),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> ExpenseSummaryResponse:
    business, _ = context
    return get_expense_summary(
        db,
        business_id=business.id,
        period=period,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/{expense_id}",
    response_model=ExpenseResponse,
    status_code=status.HTTP_200_OK,
    summary="Get expense details",
    description="Returns details for a single expense scoped to the business.",
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business or expense not found"},
    },
)
def read_expense_details(
    expense_id: int,
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> ExpenseResponse:
    business, _ = context
    expense = get_expense_for_business(db, business.id, expense_id)
    return ExpenseResponse.model_validate(expense)


@router.put(
    "/{expense_id}",
    response_model=ExpenseResponse,
    status_code=status.HTTP_200_OK,
    summary="Update expense details",
    description=(
        "Updates an active expense for authorized business members. "
        "business_id and created_by_user_id cannot be changed."
    ),
    responses={
        400: {"description": "Cancelled expense cannot be modified"},
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to update expenses"},
        404: {"description": "Business or expense not found"},
        422: {"description": "Validation error or disallowed field"},
    },
)
def update_business_expense(
    expense_id: int,
    payload: ExpenseUpdate,
    business: Business = Depends(require_business_editor),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExpenseResponse:
    updated = update_expense(db, business.id, expense_id, current_user, payload)
    return ExpenseResponse.model_validate(updated)


@router.delete(
    "/{expense_id}",
    response_model=ExpenseResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel an expense",
    description=(
        "Soft-cancels an expense (sets status='cancelled', is_active=false) "
        "while preserving audit history. Cancelled expenses are excluded from reports."
    ),
    responses={
        400: {"description": "Expense is already cancelled"},
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to cancel expenses"},
        404: {"description": "Business or expense not found"},
    },
)
def cancel_business_expense(
    expense_id: int,
    reason: str | None = Query(default=None, max_length=255),
    business: Business = Depends(require_business_editor),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExpenseResponse:
    cancelled = cancel_expense(db, business.id, expense_id, current_user, reason)
    return ExpenseResponse.model_validate(cancelled)
