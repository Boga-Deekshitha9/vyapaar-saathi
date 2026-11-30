from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_business_member_context,
    require_business_editor,
)
from app.database.connection import get_db
from app.models.business import Business
from app.models.business_member import BusinessMember
from app.schemas.customer import (
    CustomerBalanceResponse,
    CustomerCreate,
    CustomerDetailResponse,
    CustomerListResponse,
    CustomerPaymentHistoryResponse,
    CustomerPurchaseHistoryResponse,
    CustomerResponse,
    CustomerSummaryResponse,
    CustomerUpdate,
    TopCustomersResponse,
)
from app.services.customer_service import (
    create_customer,
    deactivate_customer,
    get_customer_balance,
    get_customer_detail,
    get_customer_payments,
    get_customer_purchase_history,
    get_customers_summary,
    get_top_customers,
    list_customers,
    reactivate_customer,
    update_customer,
)

router = APIRouter(
    prefix="/businesses/{business_id}/customers",
    tags=["Customers"],
)


@router.post(
    "/",
    response_model=CustomerResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new customer",
    description=(
        "Creates a new customer scoped to the specified business. Requires "
        "owner, manager, or admin role. Prevents accidental duplicates matching "
        "both name and phone/email within the same business."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to create customers"},
        404: {"description": "Business not found or user is not a member"},
        409: {"description": "Duplicate customer within the same business"},
        422: {"description": "Validation error"},
    },
)
def create_business_customer(
    payload: CustomerCreate,
    business: Business = Depends(require_business_editor),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    customer = create_customer(db, business.id, payload)
    return CustomerResponse.model_validate(customer)


@router.get(
    "/",
    response_model=CustomerListResponse,
    status_code=status.HTTP_200_OK,
    summary="List business customers",
    description=(
        "Returns paginated customers for the specified business with optional "
        "search (name, phone, email), active status filter, sorting, and sales summaries."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business not found or user is not a member"},
    },
)
def list_business_customers(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    search: str | None = Query(
        default=None, description="Search by customer name, phone, or email"
    ),
    is_active: bool | None = Query(
        default=None, description="Filter by active/inactive status"
    ),
    sort_by: str = Query(
        default="recent",
        pattern="^(recent|name)$",
        description="Sort order: 'recent' (most recently created) or 'name'",
    ),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> CustomerListResponse:
    business, _ = context
    items, total = list_customers(
        db,
        business_id=business.id,
        skip=skip,
        limit=limit,
        search=search,
        is_active=is_active,
        sort_by=sort_by,
    )
    return CustomerListResponse(
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/summary",
    response_model=CustomerSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get customer insights summary",
    description=(
        "Returns active customer count, new customers in period, repeat customers, "
        "customers with outstanding balances, and total customer outstanding amount."
    ),
    responses={
        400: {"description": "Invalid period filter"},
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business not found or user is not a member"},
    },
)
def read_customers_summary(
    period: str | None = Query(
        default=None,
        description="Preset period: 'today', 'this_week', or 'this_month'",
    ),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> CustomerSummaryResponse:
    business, _ = context
    return get_customers_summary(
        db,
        business_id=business.id,
        period=period,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/top-customers",
    response_model=TopCustomersResponse,
    status_code=status.HTTP_200_OK,
    summary="Get top customers by purchase value",
    description=(
        "Returns a paginated ranked list of customers ordered by completed "
        "purchase value, with optional date/period filtering."
    ),
    responses={
        400: {"description": "Invalid period filter"},
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business not found or user is not a member"},
    },
)
def read_top_customers(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=200),
    period: str | None = Query(
        default=None,
        description="Preset period: 'today', 'this_week', or 'this_month'",
    ),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> TopCustomersResponse:
    business, _ = context
    items, total = get_top_customers(
        db,
        business_id=business.id,
        skip=skip,
        limit=limit,
        period=period,
        start_date=start_date,
        end_date=end_date,
    )
    return TopCustomersResponse(
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{customer_id}",
    response_model=CustomerDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get customer details and summary",
    description=(
        "Returns customer profile along with completed sales count, total "
        "purchase value, amount paid, outstanding balance, and most recent purchase date."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business or customer not found"},
    },
)
def read_customer_detail(
    customer_id: int,
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> CustomerDetailResponse:
    business, _ = context
    return get_customer_detail(db, business.id, customer_id)


@router.put(
    "/{customer_id}",
    response_model=CustomerResponse,
    status_code=status.HTTP_200_OK,
    summary="Update customer details",
    description=(
        "Updates customer profile fields for authorized business members. "
        "customer_id and business_id cannot be modified."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to update customers"},
        404: {"description": "Business or customer not found"},
        409: {"description": "Duplicate customer within the same business"},
        422: {"description": "Validation error or disallowed field"},
    },
)
def update_business_customer(
    customer_id: int,
    payload: CustomerUpdate,
    business: Business = Depends(require_business_editor),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    updated = update_customer(db, business.id, customer_id, payload)
    return CustomerResponse.model_validate(updated)


@router.delete(
    "/{customer_id}",
    response_model=CustomerResponse,
    status_code=status.HTTP_200_OK,
    summary="Deactivate a customer",
    description=(
        "Soft-deactivates a customer (sets is_active=false) while preserving "
        "all historical sales, payments, and invoices. Inactive customers cannot "
        "be selected for new sales until reactivated."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to deactivate customers"},
        404: {"description": "Business or customer not found"},
    },
)
def deactivate_business_customer(
    customer_id: int,
    business: Business = Depends(require_business_editor),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    deactivated = deactivate_customer(db, business.id, customer_id)
    return CustomerResponse.model_validate(deactivated)


@router.post(
    "/{customer_id}/reactivate",
    response_model=CustomerResponse,
    status_code=status.HTTP_200_OK,
    summary="Reactivate an inactive customer",
    description="Reactivates a deactivated customer while preserving historical records.",
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to reactivate customers"},
        404: {"description": "Business or customer not found"},
    },
)
def reactivate_business_customer(
    customer_id: int,
    business: Business = Depends(require_business_editor),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    reactivated = reactivate_customer(db, business.id, customer_id)
    return CustomerResponse.model_validate(reactivated)


@router.get(
    "/{customer_id}/purchase-history",
    response_model=CustomerPurchaseHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get customer purchase history",
    description=(
        "Returns newest-first paginated purchase history with itemized product "
        "name and price snapshots. Excludes cancelled sales by default."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business or customer not found"},
    },
)
def read_customer_purchase_history(
    customer_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    include_cancelled: bool = Query(
        default=False,
        description="Include cancelled sales marked with sale_status='cancelled'",
    ),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> CustomerPurchaseHistoryResponse:
    business, _ = context
    items, total = get_customer_purchase_history(
        db,
        business_id=business.id,
        customer_id=customer_id,
        skip=skip,
        limit=limit,
        start_date=start_date,
        end_date=end_date,
        include_cancelled=include_cancelled,
    )
    return CustomerPurchaseHistoryResponse(
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{customer_id}/balance",
    response_model=CustomerBalanceResponse,
    status_code=status.HTTP_200_OK,
    summary="Get customer outstanding balance",
    description=(
        "Computes customer balance and invoice counts directly from completed "
        "Sale and Payment records."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business or customer not found"},
    },
)
def read_customer_balance(
    customer_id: int,
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> CustomerBalanceResponse:
    business, _ = context
    return get_customer_balance(db, business.id, customer_id)


@router.get(
    "/{customer_id}/payments",
    response_model=CustomerPaymentHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get customer payment history",
    description="Returns paginated payments linked to this customer's sales.",
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business or customer not found"},
    },
)
def read_customer_payments(
    customer_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> CustomerPaymentHistoryResponse:
    business, _ = context
    items, total = get_customer_payments(
        db,
        business_id=business.id,
        customer_id=customer_id,
        skip=skip,
        limit=limit,
    )
    return CustomerPaymentHistoryResponse(
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )
