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
from app.schemas.product import ProductResponse
from app.schemas.stock_movement import (
    InventorySummaryResponse,
    LowStockProductItem,
    StockAdjustRequest,
    StockInRequest,
    StockMovementListResponse,
    StockMovementResponse,
    StockOperationResponse,
    StockOutRequest,
)
from app.services.inventory_service import (
    add_stock,
    adjust_stock,
    get_inventory_summary,
    get_low_stock_products,
    list_stock_movements,
    remove_stock,
)

router = APIRouter(
    prefix="/businesses/{business_id}",
    tags=["Inventory"],
)


@router.post(
    "/products/{product_id}/stock/in",
    response_model=StockOperationResponse,
    status_code=status.HTTP_200_OK,
    summary="Add stock to a product",
    description=(
        "Atomically increases available stock for an active product and creates "
        "an IN StockMovement audit record."
    ),
    responses={
        400: {"description": "Inactive product or invalid operation"},
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to modify inventory"},
        404: {"description": "Business or product not found"},
        422: {"description": "Validation error"},
    },
)
def stock_in(
    product_id: int,
    payload: StockInRequest,
    business: Business = Depends(require_business_editor),
    db: Session = Depends(get_db),
) -> StockOperationResponse:
    product, movement = add_stock(db, business.id, product_id, payload)
    return StockOperationResponse(
        product=ProductResponse.model_validate(product),
        movement=StockMovementResponse.model_validate(movement),
    )


@router.post(
    "/products/{product_id}/stock/out",
    response_model=StockOperationResponse,
    status_code=status.HTTP_200_OK,
    summary="Remove stock from a product",
    description=(
        "Atomically decreases available stock for an active product while "
        "preventing negative stock, and creates an OUT StockMovement audit record."
    ),
    responses={
        400: {"description": "Insufficient stock or inactive product"},
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to modify inventory"},
        404: {"description": "Business or product not found"},
        422: {"description": "Validation error"},
    },
)
def stock_out(
    product_id: int,
    payload: StockOutRequest,
    business: Business = Depends(require_business_editor),
    db: Session = Depends(get_db),
) -> StockOperationResponse:
    product, movement = remove_stock(db, business.id, product_id, payload)
    return StockOperationResponse(
        product=ProductResponse.model_validate(product),
        movement=StockMovementResponse.model_validate(movement),
    )


@router.post(
    "/products/{product_id}/stock/adjust",
    response_model=StockOperationResponse,
    status_code=status.HTTP_200_OK,
    summary="Adjust product stock quantity",
    description=(
        "Atomically adjusts an active product's stock to a corrected quantity "
        "and creates an ADJUSTMENT StockMovement record with previous and new quantities."
    ),
    responses={
        400: {"description": "Inactive product"},
        401: {"description": "Missing, invalid, or expired Bearer token"},
        403: {"description": "User lacks permission to adjust inventory"},
        404: {"description": "Business or product not found"},
        422: {"description": "Validation error"},
    },
)
def stock_adjust(
    product_id: int,
    payload: StockAdjustRequest,
    business: Business = Depends(require_business_editor),
    db: Session = Depends(get_db),
) -> StockOperationResponse:
    product, movement = adjust_stock(db, business.id, product_id, payload)
    return StockOperationResponse(
        product=ProductResponse.model_validate(product),
        movement=StockMovementResponse.model_validate(movement),
    )


@router.get(
    "/products/{product_id}/stock/movements",
    response_model=StockMovementListResponse,
    status_code=status.HTTP_200_OK,
    summary="Get stock movement history",
    description=(
        "Returns paginated stock movement history for a product in newest-first order."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business or product not found"},
    },
)
def get_stock_movements(
    product_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> StockMovementListResponse:
    business, _ = context
    items, total = list_stock_movements(
        db, business.id, product_id, skip=skip, limit=limit
    )
    return StockMovementListResponse(
        items=[StockMovementResponse.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/inventory/summary",
    response_model=InventorySummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get business inventory summary",
    description=(
        "Returns aggregate active product counts, total units in stock, "
        "zero-stock count, low-stock count, and total purchase valuation."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business not found or user is not a member"},
    },
)
def read_inventory_summary(
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> InventorySummaryResponse:
    business, _ = context
    return get_inventory_summary(db, business.id)


@router.get(
    "/inventory/low-stock",
    response_model=list[LowStockProductItem],
    status_code=status.HTTP_200_OK,
    summary="List low-stock and out-of-stock products",
    description=(
        "Returns active products whose available quantity is at or below their "
        "minimum stock threshold, with optional filtering for out-of-stock only."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business not found or user is not a member"},
    },
)
def read_low_stock_products(
    out_of_stock_only: bool = Query(
        default=False,
        description="When true, return only products with zero available stock",
    ),
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> list[LowStockProductItem]:
    business, _ = context
    return get_low_stock_products(
        db, business.id, out_of_stock_only=out_of_stock_only
    )
