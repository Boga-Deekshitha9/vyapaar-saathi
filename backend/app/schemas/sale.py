from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.payment import PaymentResponse, validate_payment_method_value


class SaleItemCreate(BaseModel):
    """Line item in a sale; an optional custom unit price overrides the catalogue price."""

    model_config = ConfigDict(extra="forbid")

    product_id: int
    quantity: Decimal = Field(..., gt=0, max_digits=12, decimal_places=3)
    unit_selling_price: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    discount_amount: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2
    )
    tax_amount: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2
    )


class SaleItemResponse(BaseModel):
    """Sale item snapshot returned in sale responses."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    sale_id: int
    product_id: int
    product_name_snapshot: str | None
    unit_snapshot: str | None
    quantity: Decimal
    unit_price: Decimal
    purchase_price_at_sale: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    line_total: Decimal


class CustomerSummary(BaseModel):
    """Lightweight customer info attached to a sale."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_name: str
    phone: str | None
    email: str | None


class SaleCreate(BaseModel):
    """Request payload for recording a new sale and optional initial payment."""

    model_config = ConfigDict(extra="forbid")

    customer_id: int | None = None
    discount_amount: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2
    )
    tax_amount: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2
    )
    amount_paid: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2
    )
    payment_method: str = Field(default="cash", min_length=1, max_length=50)
    payment_reference: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=2000)
    sale_date: datetime | None = None
    items: list[SaleItemCreate] = Field(..., min_length=1)

    @field_validator("payment_method")
    @classmethod
    def validate_payment_method(cls, value: str) -> str:
        return validate_payment_method_value(value)

    @field_validator("payment_reference", "notes")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class SaleCancelRequest(BaseModel):
    """Request payload for cancelling a completed sale."""

    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=1, max_length=255)

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("reason cannot be blank")
        return cleaned


class SaleResponse(BaseModel):
    """Complete sale details including items, payments, and customer snapshot."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    customer_id: int | None
    created_by_user_id: int | None
    invoice_number: str
    subtotal: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    payment_status: str
    sale_status: str
    notes: str | None
    cancelled_at: datetime | None
    cancellation_reason: str | None
    sale_date: datetime
    created_at: datetime
    customer: CustomerSummary | None = None
    items: list[SaleItemResponse] = []
    payments: list[PaymentResponse] = []


class SaleListResponse(BaseModel):
    """Paginated list of sales."""

    items: list[SaleResponse]
    total: int
    skip: int
    limit: int


class SalesSummaryResponse(BaseModel):
    """Aggregate sales and gross profit metrics (excluding cancelled sales)."""

    total_sales: int
    total_sales_revenue: Decimal
    total_amount_collected: Decimal
    total_pending_amount: Decimal
    total_discounts: Decimal
    total_tax_collected: Decimal
    total_cost_of_goods_sold: Decimal
    gross_profit: Decimal
