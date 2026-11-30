from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.payment import validate_payment_method_value

STANDARD_EXPENSE_CATEGORIES = {
    "rent": "Rent",
    "electricity": "Electricity",
    "water": "Water",
    "internet": "Internet",
    "employee salaries": "Employee salaries",
    "transportation": "Transportation",
    "packaging": "Packaging",
    "raw materials": "Raw materials",
    "maintenance": "Maintenance",
    "marketing": "Marketing",
    "equipment": "Equipment",
    "delivery": "Delivery",
    "food and refreshments": "Food and refreshments",
    "other": "Other",
}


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


def normalize_expense_category(value: str) -> str:
    cleaned = _strip_required(value, "category")
    return STANDARD_EXPENSE_CATEGORIES.get(cleaned.lower(), cleaned)


class ExpenseCreate(BaseModel):
    """Request payload for recording a business expense."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1, max_length=200)
    category: str = Field(..., min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    expense_date: datetime | None = None
    payment_method: str = Field(default="cash", min_length=1, max_length=50)
    vendor_name: str | None = Field(default=None, max_length=200)
    reference_number: str | None = Field(default=None, max_length=120)
    receipt_url: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return _strip_required(value, "title")

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        return normalize_expense_category(value)

    @field_validator("payment_method")
    @classmethod
    def validate_payment_method(cls, value: str) -> str:
        return validate_payment_method_value(value)

    @field_validator(
        "description", "vendor_name", "reference_number", "receipt_url", "notes"
    )
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class ExpenseUpdate(BaseModel):
    """Request payload for updating an active expense (blocks business_id & created_by_user_id)."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    expense_date: datetime | None = None
    payment_method: str | None = Field(default=None, min_length=1, max_length=50)
    vendor_name: str | None = Field(default=None, max_length=200)
    reference_number: str | None = Field(default=None, max_length=120)
    receipt_url: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required(value, "title")

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_expense_category(value)

    @field_validator("payment_method")
    @classmethod
    def validate_payment_method(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_payment_method_value(value)

    @field_validator(
        "description", "vendor_name", "reference_number", "receipt_url", "notes"
    )
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class ExpenseResponse(BaseModel):
    """Expense record representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    title: str | None
    category: str
    description: str | None
    amount: Decimal
    expense_date: datetime
    payment_method: str | None
    vendor_name: str | None
    reference_number: str | None
    receipt_url: str | None
    notes: str | None
    status: str
    is_active: bool
    cancelled_at: datetime | None
    cancellation_reason: str | None
    created_by_user_id: int | None
    updated_by_user_id: int | None
    created_at: datetime
    updated_at: datetime


class ExpenseListResponse(BaseModel):
    """Paginated list of expenses."""

    items: list[ExpenseResponse]
    total: int
    skip: int
    limit: int


class ExpenseCategoryBreakdown(BaseModel):
    """Category-level expense count and amount."""

    category: str
    count: int
    total_amount: Decimal


class ExpensePeriodTotal(BaseModel):
    """Daily or monthly expense total."""

    period: str
    count: int
    total_amount: Decimal


class ExpenseSummaryResponse(BaseModel):
    """Summary of active expenses for a business."""

    total_expense_amount: Decimal
    total_expenses_count: int
    highest_expense: Decimal
    average_expense_amount: Decimal
    by_category: list[ExpenseCategoryBreakdown]
    daily_totals: list[ExpensePeriodTotal]
    monthly_totals: list[ExpensePeriodTotal]
