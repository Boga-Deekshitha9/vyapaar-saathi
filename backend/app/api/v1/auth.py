from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
    TokenResponse,
)
from app.schemas.user import UserResponse
from app.services.auth_service import login_user, register_user
from app.services.demo_service import create_demo_session

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/demo",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start an isolated demo business session",
    description=(
        "Creates a fictional demo user and business with independent sample "
        "records, then returns a normal scoped access token."
    ),
)
def start_demo_session(db: Session = Depends(get_db)) -> TokenResponse:
    try:
        return create_demo_session(db)
    except Exception:
        db.rollback()
        raise


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
    description=(
        "Creates a new user account with a validated email, strong password "
        "(Argon2 hashed), name, and optional phone number."
    ),
    responses={
        409: {"description": "Email is already registered"},
        422: {"description": "Validation error"},
    },
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> UserResponse:
    user = register_user(db, payload)
    return UserResponse.model_validate(user)


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Log in with email and password",
    description=(
        "Verifies email and password credentials and returns a signed JWT "
        "access token along with expiry information and user profile."
    ),
    responses={
        401: {"description": "Invalid email or password"},
        422: {"description": "Validation error"},
    },
)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    return login_user(db, payload)


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current authenticated user",
    description="Returns the profile of the user authenticated by the Bearer JWT token.",
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
    },
)
def read_current_user(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Log out current user",
    description=(
        "Stateless JWT logout endpoint. Clients must discard the stored access "
        "token. No server-side token revocation list is maintained; tokens "
        "expire automatically at their configured `exp` timestamp."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
    },
)
def logout(
    _: User = Depends(get_current_user),
) -> LogoutResponse:
    return LogoutResponse(
        message="Logged out successfully. Discard the access token on the client.",
        strategy="stateless_token_expiry",
    )
