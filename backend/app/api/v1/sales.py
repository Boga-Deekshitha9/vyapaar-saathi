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
from app.schemas.payment import PaymentResponse, SalePaymentCreate
from app.schemas.sale import (
    SaleCancelRequest,
    SaleCreate,
    SaleListResponse,
    SaleResponse,
    SalesSummaryResponse,
)
from app.services.payment_service import list_sale_payments, record_sale_payment
from app.services.sale_service import (
    cancel_sale,
    create_sale,
    get_sale_for_business,
    get_sales_summary,
    list_sales,
)

router = APIRouter(
    prefix="/businesses/{business_id}/sales",
    tags=["Sales"],
)


@router.post(
    "/",
    response_model=SaleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new sale",
    description=(
        "Records a new sale atomically: validates products and stock, resolves "
        "unit/purchase prices server-side, generates a unique per-business invoice "
        "number, deducts inventory, creates OUT StockMovement records, and "
        "records an initial Payment if amount_paid > 0."
    ),
    responses={
        400: {"description": "Insufficient stock, inactive product, or invalid discount/payment"},
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to record sales"},
        404: {"description": "Business, product, or customer not found"},
        422: {"description": "Validation error"},
    },
)
def create_business_sale(
    payload: SaleCreate,
    business: Business = Depends(require_business_editor),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SaleResponse:
    sale = create_sale(db, business, current_user, payload)
    return SaleResponse.model_validate(sale)


@router.get(
    "/",
    response_model=SaleListResponse,
    status_code=status.HTTP_200_OK,
    summary="List business sales",
    description=(
        "Returns paginated sales for the specified business in newest-first order "
        "with optional date range, invoice search, customer, and payment status filters."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business not found or user is not a member"},
    },
)
def list_business_sales(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    invoice_number: str | None = Query(
        default=None, description="Search by invoice number"
    ),
    customer_id: int | None = Query(default=None),
    payment_status: str | None = Query(
        default=None, description="Filter by unpaid, partially_paid, or paid"
    ),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> SaleListResponse:
    business, _ = context
    items, total = list_sales(
        db,
        business_id=business.id,
        skip=skip,
        limit=limit,
        start_date=start_date,
        end_date=end_date,
        invoice_search=invoice_number,
        customer_id=customer_id,
        payment_status=payment_status,
    )
    return SaleListResponse(
        items=[SaleResponse.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/summary",
    response_model=SalesSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get sales and gross profit summary",
    description=(
        "Returns sales count, revenue, collections, pending balance, discounts, "
        "tax, COGS (using purchase_price_at_sale), and gross profit for completed "
        "sales (excluding cancelled sales)."
    ),
    responses={
        400: {"description": "Invalid period filter"},
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business not found or user is not a member"},
    },
)
def read_sales_summary(
    period: str | None = Query(
        default=None,
        description="Preset period: 'today', 'this_week', or 'this_month'",
    ),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> SalesSummaryResponse:
    business, _ = context
    return get_sales_summary(
        db,
        business_id=business.id,
        period=period,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/{sale_id}",
    response_model=SaleResponse,
    status_code=status.HTTP_200_OK,
    summary="Get sale details",
    description="Returns full sale details scoped to the specified business.",
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business or sale not found"},
    },
)
def read_sale_details(
    sale_id: int,
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> SaleResponse:
    business, _ = context
    sale = get_sale_for_business(db, business.id, sale_id)
    return SaleResponse.model_validate(sale)


@router.post(
    "/{sale_id}/cancel",
    response_model=SaleResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel a completed sale",
    description=(
        "Cancels a completed sale without deleting it, restores sold quantities "
        "to inventory with IN StockMovement records, and preserves payment history."
    ),
    responses={
        400: {"description": "Sale is already cancelled"},
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to cancel sales"},
        404: {"description": "Business or sale not found"},
    },
)
def cancel_business_sale(
    sale_id: int,
    payload: SaleCancelRequest,
    business: Business = Depends(require_business_editor),
    db: Session = Depends(get_db),
) -> SaleResponse:
    sale = cancel_sale(db, business.id, sale_id, payload)
    return SaleResponse.model_validate(sale)


@router.post(
    "/{sale_id}/payments",
    response_model=PaymentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a payment against a sale",
    description=(
        "Records a full or partial payment against an unpaid or partially paid "
        "sale and updates amount_paid, balance_due, and payment_status."
    ),
    responses={
        400: {"description": "Overpayment or cancelled sale"},
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to record payments"},
        404: {"description": "Business or sale not found"},
    },
)
def create_sale_payment(
    sale_id: int,
    payload: SalePaymentCreate,
    business: Business = Depends(require_business_editor),
    db: Session = Depends(get_db),
) -> PaymentResponse:
    payment = record_sale_payment(db, business.id, sale_id, payload)
    return PaymentResponse.model_validate(payment)


@router.get(
    "/{sale_id}/payments",
    response_model=list[PaymentResponse],
    status_code=status.HTTP_200_OK,
    summary="List payments for a sale",
    description="Returns all payment records associated with the specified sale.",
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business or sale not found"},
    },
)
def read_sale_payments(
    sale_id: int,
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> list[PaymentResponse]:
    business, _ = context
    payments = list_sale_payments(db, business.id, sale_id)
    return [PaymentResponse.model_validate(p) for p in payments]
