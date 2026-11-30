from __future__ import annotations

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

PHONE_PATTERN = re.compile(r"^\+?[0-9\s\-()]{7,30}$")


def normalize_name(value: str) -> str:
    """Strip whitespace and ensure a non-empty name."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Name cannot be blank")
    return cleaned


def normalize_optional_phone(value: str | None) -> str | None:
    """Normalize optional phone numbers and validate basic format."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if not PHONE_PATTERN.match(cleaned):
        raise ValueError(
            "Phone number must be 7-30 characters and contain only digits, spaces, '+', '-', or parentheses"
        )
    digits_only = re.sub(r"\D", "", cleaned)
    if len(digits_only) < 7 or len(digits_only) > 15:
        raise ValueError("Phone number must contain between 7 and 15 digits")
    return cleaned


class UserCreate(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=150)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    phone: str | None = Field(default=None, max_length=30)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None


class UserProfileUpdate(BaseModel):
    """Schema for updating the authenticated user's basic profile."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
        description="Updated full name of the user",
    )
    phone: str | None = Field(
        default=None,
        max_length=30,
        description="Updated phone number (optional; send null or empty string to clear)",
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_name(value)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_optional_phone(value)


class UserResponse(BaseModel):
    """Safe user profile representation (excludes password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    phone: str | None
    is_active: bool
    created_at: datetime
