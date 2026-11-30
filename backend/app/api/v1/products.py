from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_business_member_context,
    require_business_editor,
)
from app.database.connection import get_db
from app.models.business import Business
from app.models.business_member import BusinessMember
from app.schemas.product import (
    ProductCreate,
    ProductListResponse,
    ProductResponse,
    ProductUpdate,
)
from app.services.product_service import (
    create_product,
    deactivate_product,
    get_product_for_business,
    list_products,
    update_product,
)

router = APIRouter(
    prefix="/businesses/{business_id}/products",
    tags=["Products"],
)


@router.post(
    "/",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new product",
    description=(
        "Creates a new product for the specified business. Requires owner, "
        "manager, or admin role. If initial stock > 0, an initial IN "
        "StockMovement record is created atomically."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to create products"},
        404: {"description": "Business not found or user is not a member"},
        409: {"description": "Duplicate SKU within the same business"},
        422: {"description": "Validation error"},
    },
)
def create_business_product(
    payload: ProductCreate,
    business: Business = Depends(require_business_editor),
    db: Session = Depends(get_db),
) -> ProductResponse:
    product = create_product(db, business, payload)
    return ProductResponse.model_validate(product)


@router.get(
    "/",
    response_model=ProductListResponse,
    status_code=status.HTTP_200_OK,
    summary="List business products",
    description=(
        "Returns paginated products belonging to the specified business with "
        "optional search by name/SKU and filters for category and active status."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business not found or user is not a member"},
    },
)
def list_business_products(
    skip: int = Query(default=0, ge=0, description="Number of records to skip"),
    limit: int = Query(
        default=50, ge=1, le=200, description="Maximum records to return"
    ),
    search: str | None = Query(
        default=None, description="Search by product name or SKU"
    ),
    category: str | None = Query(default=None, description="Filter by category"),
    is_active: bool | None = Query(
        default=None, description="Filter by active/inactive status"
    ),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> ProductListResponse:
    business, _ = context
    items, total = list_products(
        db,
        business_id=business.id,
        skip=skip,
        limit=limit,
        search=search,
        category=category,
        is_active=is_active,
    )
    return ProductListResponse(
        items=[ProductResponse.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{product_id}",
    response_model=ProductResponse,
    status_code=status.HTTP_200_OK,
    summary="Get product details",
    description="Returns product details scoped to the requested business.",
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business or product not found"},
    },
)
def get_business_product(
    product_id: int,
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> ProductResponse:
    business, _ = context
    product = get_product_for_business(db, business.id, product_id)
    return ProductResponse.model_validate(product)


@router.put(
    "/{product_id}",
    response_model=ProductResponse,
    status_code=status.HTTP_200_OK,
    summary="Update product details",
    description=(
        "Updates product metadata and pricing for authorized business members. "
        "Stock quantity and business_id cannot be changed through this endpoint."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to update products"},
        404: {"description": "Business or product not found"},
        409: {"description": "Duplicate SKU within the same business"},
        422: {"description": "Validation error or disallowed field"},
    },
)
def update_business_product(
    product_id: int,
    payload: ProductUpdate,
    business: Business = Depends(require_business_editor),
    db: Session = Depends(get_db),
) -> ProductResponse:
    product = get_product_for_business(db, business.id, product_id)
    updated = update_product(db, product, payload)
    return ProductResponse.model_validate(updated)


@router.delete(
    "/{product_id}",
    response_model=ProductResponse,
    status_code=status.HTTP_200_OK,
    summary="Deactivate a product",
    description=(
        "Soft-deletes a product by setting is_active=false while preserving "
        "all historical StockMovement records."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to deactivate products"},
        404: {"description": "Business or product not found"},
    },
)
def deactivate_business_product(
    product_id: int,
    business: Business = Depends(require_business_editor),
    db: Session = Depends(get_db),
) -> ProductResponse:
    product = get_product_for_business(db, business.id, product_id)
    deactivated = deactivate_product(db, product)
    return ProductResponse.model_validate(deactivated)
