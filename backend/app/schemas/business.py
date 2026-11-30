from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.user import normalize_optional_phone

ALLOWED_LANGUAGES = {"en", "hi", "te"}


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


def _validate_language(value: str) -> str:
    cleaned = value.strip().lower()
    if cleaned not in ALLOWED_LANGUAGES:
        raise ValueError(
            "preferred_language must be one of: 'en' (English), 'hi' (Hindi), 'te' (Telugu)"
        )
    return cleaned


class BusinessCreate(BaseModel):
    """Request payload for creating a new business."""

    model_config = ConfigDict(extra="forbid")

    business_name: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Name of the business",
    )
    business_type: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description=(
            "Business category (e.g., Saree shop, Boutique, Grocery store, "
            "Jewellery shop, Tailoring, Home-based food, Handicrafts, Retail store, Other)"
        ),
    )
    description: str | None = Field(
        default=None,
        max_length=2000,
        description="Optional description of the business",
    )
    contact_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
        description="Owner or primary contact name (defaults to authenticated user's name)",
    )
    phone: str = Field(
        ...,
        min_length=7,
        max_length=30,
        description="Primary business phone number",
    )
    email: EmailStr | None = Field(
        default=None,
        max_length=255,
        description="Optional business contact email",
    )
    address: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    pincode: str | None = Field(default=None, max_length=20)
    preferred_language: str = Field(
        default="en",
        max_length=10,
        description="Preferred language: 'en' (English, default), 'hi' (Hindi), or 'te' (Telugu)",
    )
    currency: str = Field(
        default="INR",
        min_length=3,
        max_length=10,
        description="ISO currency code (default: INR)",
    )

    @field_validator("business_name")
    @classmethod
    def validate_business_name(cls, value: str) -> str:
        return _strip_required(value, "business_name")

    @field_validator("business_type")
    @classmethod
    def validate_business_type(cls, value: str) -> str:
        return _strip_required(value, "business_type")

    @field_validator("description", "address", "city", "state", "pincode")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)

    @field_validator("contact_name")
    @classmethod
    def validate_contact_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required(value, "contact_name")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        normalized = normalize_optional_phone(value)
        if normalized is None:
            raise ValueError("phone cannot be blank")
        return normalized

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> str | None:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("preferred_language")
    @classmethod
    def validate_preferred_language(cls, value: str) -> str:
        return _validate_language(value)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return _strip_required(value, "currency").upper()


class BusinessUpdate(BaseModel):
    """Request payload for updating an existing business (owner_id cannot be changed)."""

    model_config = ConfigDict(extra="forbid")

    business_name: str | None = Field(default=None, min_length=1, max_length=200)
    business_type: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    contact_name: str | None = Field(default=None, min_length=1, max_length=150)
    phone: str | None = Field(default=None, min_length=7, max_length=30)
    email: EmailStr | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    pincode: str | None = Field(default=None, max_length=20)
    preferred_language: str | None = Field(default=None, max_length=10)
    currency: str | None = Field(default=None, min_length=3, max_length=10)

    @field_validator("business_name")
    @classmethod
    def validate_business_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required(value, "business_name")

    @field_validator("business_type")
    @classmethod
    def validate_business_type(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required(value, "business_type")

    @field_validator("description", "address", "city", "state", "pincode")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        return _strip_optional(value)

    @field_validator("contact_name")
    @classmethod
    def validate_contact_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required(value, "contact_name")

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

    @field_validator("preferred_language")
    @classmethod
    def validate_preferred_language(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_language(value)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required(value, "currency").upper()


class BusinessResponse(BaseModel):
    """Full business representation returned by API endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    business_name: str
    business_type: str
    description: str | None
    contact_name: str | None
    phone: str | None
    email: str | None
    address: str | None
    city: str | None
    state: str | None
    pincode: str | None
    preferred_language: str
    currency: str
    is_active: bool
    owner_id: int
    created_at: datetime
