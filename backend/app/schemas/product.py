from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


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


class ProductCreate(BaseModel):
    """Request payload for creating a product within a business."""

    model_config = ConfigDict(extra="forbid")

    product_name: str = Field(..., min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, max_length=100)
    sku: str | None = Field(default=None, max_length=100)
    unit: str = Field(
        default="piece",
        min_length=1,
        max_length=50,
        description="Unit of measurement (e.g., piece, kg, gram, litre, packet, box, meter, set, dozen)",
    )
    purchase_price: Decimal = Field(..., ge=0, max_digits=12, decimal_places=2)
    selling_price: Decimal = Field(..., ge=0, max_digits=12, decimal_places=2)
    current_stock: Decimal = Field(
        default=Decimal("0.000"), ge=0, max_digits=12, decimal_places=3
    )
    low_stock_threshold: Decimal = Field(
        default=Decimal("5.000"), ge=0, max_digits=12, decimal_places=3
    )
    is_active: bool = True

    @field_validator("product_name")
    @classmethod
    def validate_product_name(cls, value: str) -> str:
        return _strip_required(value, "product_name")

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, value: str) -> str:
        return _strip_required(value, "unit")

    @field_validator("description", "category", "sku")
    @classmethod
    def normalize_optional_fields(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class ProductUpdate(BaseModel):
    """Request payload for updating product details (excludes current_stock and business_id)."""

    model_config = ConfigDict(extra="forbid")

    product_name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, max_length=100)
    sku: str | None = Field(default=None, max_length=100)
    unit: str | None = Field(default=None, min_length=1, max_length=50)
    purchase_price: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    selling_price: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    low_stock_threshold: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=3
    )

    @field_validator("product_name")
    @classmethod
    def validate_product_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required(value, "product_name")

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required(value, "unit")

    @field_validator("description", "category", "sku")
    @classmethod
    def normalize_optional_fields(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class ProductResponse(BaseModel):
    """Product representation returned by API endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    product_name: str
    description: str | None
    category: str | None
    sku: str | None
    purchase_price: Decimal
    selling_price: Decimal
    current_stock: Decimal
    low_stock_threshold: Decimal
    unit: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductListResponse(BaseModel):
    """Paginated list of products."""

    items: list[ProductResponse]
    total: int
    skip: int
    limit: int
