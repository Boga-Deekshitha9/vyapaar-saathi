from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_PAYMENT_METHODS = {"cash", "upi", "card", "bank_transfer", "other"}


def validate_payment_method_value(value: str) -> str:
    cleaned = value.strip().lower()
    if cleaned not in ALLOWED_PAYMENT_METHODS:
        raise ValueError(
            f"payment_method must be one of: {sorted(ALLOWED_PAYMENT_METHODS)}"
        )
    return cleaned


class PaymentCreate(BaseModel):
    sale_id: int
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    payment_method: str = Field(..., min_length=1, max_length=50)
    payment_date: datetime | None = None
    reference_number: str | None = Field(default=None, max_length=120)
    notes: str | None = None


class SalePaymentCreate(BaseModel):
    """Request payload for recording a payment against an existing sale."""

    model_config = ConfigDict(extra="forbid")

    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    payment_method: str = Field(..., min_length=1, max_length=50)
    payment_date: datetime | None = None
    reference_number: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("payment_method")
    @classmethod
    def validate_method(cls, value: str) -> str:
        return validate_payment_method_value(value)

    @field_validator("reference_number", "notes")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class PaymentResponse(BaseModel):
    """Payment record representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    sale_id: int
    amount: Decimal
    payment_method: str
    payment_date: datetime
    reference_number: str | None
    notes: str | None
    created_at: datetime
