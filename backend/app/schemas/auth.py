from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.user import UserResponse, normalize_name, normalize_optional_phone


class RegisterRequest(BaseModel):
    """Request payload for user registration."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=150,
        description="Full name of the user",
    )
    email: EmailStr = Field(
        ...,
        max_length=255,
        description="Valid email address for login",
    )
    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="Password (at least 8 characters, including at least 1 letter and 1 digit)",
    )
    phone: str | None = Field(
        default=None,
        max_length=30,
        description="Optional phone number",
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return normalize_name(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Password cannot be blank or whitespace only")
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if not any(ch.isalpha() for ch in value):
            raise ValueError("Password must contain at least one letter")
        if not any(ch.isdigit() for ch in value):
            raise ValueError("Password must contain at least one digit")
        return value

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_optional_phone(value)


class LoginRequest(BaseModel):
    """Request payload for email/password login."""

    email: EmailStr = Field(..., description="Registered email address")
    password: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Account password",
    )

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class TokenResponse(BaseModel):
    """JWT access token response returned on successful login."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="Token expiration time in seconds")
    user_id: int
    user: UserResponse


class LogoutResponse(BaseModel):
    """Response returned by the stateless logout endpoint."""

    message: str
    strategy: str
