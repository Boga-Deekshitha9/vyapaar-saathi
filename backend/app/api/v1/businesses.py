from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_business_member_context,
    get_current_user,
    require_business_editor,
    require_business_owner,
)
from app.database.connection import get_db
from app.models.business import Business
from app.models.business_member import BusinessMember
from app.models.user import User
from app.schemas.business import BusinessCreate, BusinessResponse, BusinessUpdate
from app.services.business_service import (
    create_business,
    deactivate_business,
    list_user_businesses,
    update_business,
)

router = APIRouter(prefix="/businesses", tags=["Businesses"])


@router.post(
    "/",
    response_model=BusinessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new business",
    description=(
        "Creates a new business owned by the authenticated user and automatically "
        "creates a BusinessMember record with the 'owner' role."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        422: {"description": "Validation error"},
    },
)
def create_my_business(
    payload: BusinessCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BusinessResponse:
    business = create_business(db, current_user, payload)
    return BusinessResponse.model_validate(business)


@router.get(
    "/",
    response_model=list[BusinessResponse],
    status_code=status.HTTP_200_OK,
    summary="List my businesses",
    description=(
        "Returns all businesses that the authenticated user belongs to via "
        "BusinessMember records."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
    },
)
def get_my_businesses(
    include_inactive: bool = Query(
        default=False,
        description="Include deactivated businesses owned or joined by the user",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[BusinessResponse]:
    businesses = list_user_businesses(
        db,
        user_id=current_user.id,
        include_inactive=include_inactive,
    )
    return [BusinessResponse.model_validate(item) for item in businesses]


@router.get(
    "/{business_id}",
    response_model=BusinessResponse,
    status_code=status.HTTP_200_OK,
    summary="Get business details",
    description=(
        "Returns details for a specific business if the authenticated user is a "
        "member of that business."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business not found or user is not a member"},
    },
)
def get_business_details(
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
) -> BusinessResponse:
    business, _ = context
    return BusinessResponse.model_validate(business)


@router.put(
    "/{business_id}",
    response_model=BusinessResponse,
    status_code=status.HTTP_200_OK,
    summary="Update business details",
    description=(
        "Updates details of a business for authorized members (owner/manager/admin). "
        "Business ownership cannot be changed through this endpoint."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User does not have permission to update this business"},
        404: {"description": "Business not found or user is not a member"},
        422: {"description": "Validation error or disallowed field"},
    },
)
def update_my_business(
    payload: BusinessUpdate,
    business: Business = Depends(require_business_editor),
    db: Session = Depends(get_db),
) -> BusinessResponse:
    updated = update_business(db, business, payload)
    return BusinessResponse.model_validate(updated)


@router.delete(
    "/{business_id}",
    response_model=BusinessResponse,
    status_code=status.HTTP_200_OK,
    summary="Deactivate a business",
    description=(
        "Safely deactivates a business (sets is_active=false) instead of "
        "permanently deleting data. Only the business owner can deactivate it."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "Only the business owner can deactivate this business"},
        404: {"description": "Business not found or user is not a member"},
    },
)
def deactivate_my_business(
    business: Business = Depends(require_business_owner),
    db: Session = Depends(get_db),
) -> BusinessResponse:
    deactivated = deactivate_business(db, business)
    return BusinessResponse.model_validate(deactivated)
