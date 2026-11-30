from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.user import normalize_optional_phone


def _strip_required(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be blank")
    return cleaned


def _strip_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class CustomerCreate(BaseModel):
    """Request payload for creating a customer within a business."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    customer_name: str = Field(
        ...,
        validation_alias=AliasChoices("customer_name", "name"),
        min_length=1,
        max_length=200,
        description="Customer full name",
    )
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=1000)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    pincode: str | None = Field(default=None, max_length=20)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("customer_name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _strip_required(value, "customer_name")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_optional_phone(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> str | None:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("address", "city", "state", "pincode", "notes")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class CustomerUpdate(BaseModel):
    """Request payload for updating customer profile (blocks customer_id and business_id)."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    customer_name: str | None = Field(
        default=None,
        validation_alias=AliasChoices("customer_name", "name"),
        min_length=1,
        max_length=200,
    )
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=1000)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    pincode: str | None = Field(default=None, max_length=20)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("customer_name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required(value, "customer_name")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_optional_phone(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> str | None:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("address", "city", "state", "pincode", "notes")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class CustomerResponse(BaseModel):
    """Base customer profile response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    customer_name: str
    phone: str | None
    email: str | None
    address: str | None
    city: str | None
    state: str | None
    pincode: str | None
    notes: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CustomerListItem(CustomerResponse):
    """Customer profile with lightweight sales/balance summary."""

    total_completed_sales: int = 0
    total_purchase_value: Decimal = Decimal("0.00")
    total_outstanding_balance: Decimal = Decimal("0.00")


class CustomerListResponse(BaseModel):
    """Paginated list of customers."""

    items: list[CustomerListItem]
    total: int
    skip: int
    limit: int


class CustomerDetailResponse(CustomerResponse):
    """Detailed customer profile with transaction summary."""

    total_completed_sales: int
    total_purchase_value: Decimal
    total_amount_paid: Decimal
    total_outstanding_balance: Decimal
    most_recent_purchase_date: datetime | None


class CustomerPurchaseItem(BaseModel):
    """Line item snapshot in customer purchase history."""

    product_id: int
    product_name: str
    unit: str | None
    quantity: Decimal
    unit_selling_price: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    line_total: Decimal


class CustomerPurchaseHistoryEntry(BaseModel):
    """Single sale entry in customer purchase history."""

    sale_id: int
    invoice_number: str
    sale_date: datetime
    sale_status: str
    items: list[CustomerPurchaseItem]
    sale_total: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    payment_status: str


class CustomerPurchaseHistoryResponse(BaseModel):
    """Paginated customer purchase history."""

    items: list[CustomerPurchaseHistoryEntry]
    total: int
    skip: int
    limit: int


class CustomerBalanceResponse(BaseModel):
    """Customer balance and invoice breakdown derived from sales and payments."""

    customer_id: int
    total_completed_sale_value: Decimal
    total_successful_payments: Decimal
    total_outstanding_balance: Decimal
    unpaid_invoices_count: int
    partially_paid_invoices_count: int
    fully_paid_invoices_count: int
    cancelled_sales_count: int
    cancelled_sales_payments_total: Decimal


class CustomerPaymentEntry(BaseModel):
    """Single payment record linked to a customer's sale."""

    payment_id: int
    sale_id: int
    invoice_number: str
    sale_status: str
    payment_amount: Decimal
    payment_method: str
    payment_date: datetime
    reference_number: str | None
    notes: str | None


class CustomerPaymentHistoryResponse(BaseModel):
    """Paginated customer payment history."""

    items: list[CustomerPaymentEntry]
    total: int
    skip: int
    limit: int


class CustomerSummaryResponse(BaseModel):
    """Business-level customer insights and summary."""

    total_active_customers: int
    new_customers: int
    customers_with_completed_purchases: int
    customers_with_outstanding_balances: int
    total_customer_outstanding_amount: Decimal
    repeat_customers: int
    customers_with_no_purchases: int


class TopCustomerItem(BaseModel):
    """Ranked customer entry by completed purchase value."""

    customer_id: int
    customer_name: str
    number_of_purchases: int
    total_purchase_value: Decimal
    total_amount_paid: Decimal
    outstanding_balance: Decimal


class TopCustomersResponse(BaseModel):
    """Paginated ranked list of top customers."""

    items: list[TopCustomerItem]
    total: int
    skip: int
    limit: int
