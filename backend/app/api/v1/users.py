from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.user import UserProfileUpdate, UserResponse
from app.services.auth_service import update_user_profile

router = APIRouter(prefix="/users", tags=["Users"])


@router.put(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Update current user's profile",
    description=(
        "Allows the authenticated user to update their name and optional phone "
        "number. Email updates are not permitted through this endpoint."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        422: {"description": "Validation error or disallowed field"},
    },
)
def update_my_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    updated_user = update_user_profile(db, current_user, payload)
    return UserResponse.model_validate(updated_user)
