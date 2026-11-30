from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import TokenValidationError, decode_access_token
from app.database.connection import get_db
from app.models.business import Business
from app.models.business_member import BusinessMember
from app.models.user import User
from app.services.auth_service import get_user_by_id
from app.services.business_service import (
    AUTHORIZED_UPDATE_ROLES,
    OWNER_ROLE,
    get_business_with_membership,
)

bearer_scheme = HTTPBearer(
    auto_error=False,
    description="JWT Bearer access token obtained from POST /api/v1/auth/login",
)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate the Bearer JWT token and return the authenticated active User."""
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise _unauthorized("Not authenticated")

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except (TokenValidationError, KeyError, TypeError, ValueError) as exc:
        raise _unauthorized("Invalid or expired token") from exc

    user = get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        raise _unauthorized("Invalid or expired token")

    return user


def get_business_member_context(
    business_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> tuple[Business, BusinessMember]:
    """Verify the current user is a member of the requested business."""
    context = get_business_with_membership(db, current_user.id, business_id)
    if context is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Business not found",
        )
    return context


def require_business_editor(
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
) -> Business:
    """Ensure the authenticated member has permission to update the business."""
    business, membership = context
    if membership.role not in AUTHORIZED_UPDATE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this business",
        )
    return business


def require_business_owner(
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
) -> Business:
    """Ensure the authenticated member is the business owner."""
    business, membership = context
    if membership.role != OWNER_ROLE or business.owner_id != membership.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the business owner can perform this action",
        )
    return business
