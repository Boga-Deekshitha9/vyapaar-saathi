from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.product import ProductResponse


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


class StockInRequest(BaseModel):
    """Request payload for adding stock to a product."""

    model_config = ConfigDict(extra="forbid")

    quantity: Decimal = Field(
        ..., gt=0, max_digits=12, decimal_places=3, description="Quantity to add (> 0)"
    )
    reason: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=1000)
    reference_number: str | None = Field(default=None, max_length=100)

    @field_validator("reason", "notes", "reference_number")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class StockOutRequest(BaseModel):
    """Request payload for removing stock from a product."""

    model_config = ConfigDict(extra="forbid")

    quantity: Decimal = Field(
        ..., gt=0, max_digits=12, decimal_places=3, description="Quantity to remove (> 0)"
    )
    reason: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Reason for stock removal (e.g., Damaged, Sample, Manual dispatch)",
    )
    notes: str | None = Field(default=None, max_length=1000)
    reference_number: str | None = Field(default=None, max_length=100)

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        return _strip_required(value, "reason")

    @field_validator("notes", "reference_number")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class StockAdjustRequest(BaseModel):
    """Request payload for adjusting a product's stock to a target quantity."""

    model_config = ConfigDict(extra="forbid")

    adjusted_quantity: Decimal = Field(
        ...,
        ge=0,
        max_digits=12,
        decimal_places=3,
        description="Corrected total stock quantity (>= 0)",
    )
    reason: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Reason for inventory adjustment",
    )
    notes: str | None = Field(default=None, max_length=1000)
    reference_number: str | None = Field(default=None, max_length=100)

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        return _strip_required(value, "reason")

    @field_validator("notes", "reference_number")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class StockMovementResponse(BaseModel):
    """Representation of a single stock movement audit record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    product_id: int
    movement_type: str
    quantity: Decimal
    previous_quantity: Decimal | None
    new_quantity: Decimal | None
    reason: str | None
    reference_number: str | None
    reference_type: str | None
    reference_id: int | None
    notes: str | None
    created_at: datetime


class StockOperationResponse(BaseModel):
    """Combined response returned after a stock IN/OUT/ADJUSTMENT operation."""

    product: ProductResponse
    movement: StockMovementResponse


class StockMovementListResponse(BaseModel):
    """Paginated list of stock movements."""

    items: list[StockMovementResponse]
    total: int
    skip: int
    limit: int


class InventorySummaryResponse(BaseModel):
    """Aggregate inventory metrics for a business."""

    total_active_products: int
    total_units_in_stock: Decimal
    zero_stock_products: int
    low_stock_products: int
    total_inventory_purchase_value: Decimal


class LowStockProductItem(BaseModel):
    """Low-stock or out-of-stock product details."""

    product_id: int
    product_name: str
    available_quantity: Decimal
    minimum_stock_threshold: Decimal
    unit: str
    category: str | None
    is_out_of_stock: bool
