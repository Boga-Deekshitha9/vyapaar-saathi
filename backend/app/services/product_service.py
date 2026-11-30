from __future__ import annotations

from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.schemas.product import ProductCreate, ProductUpdate


def _ensure_unique_sku(
    db: Session,
    business_id: int,
    sku: str | None,
    exclude_product_id: int | None = None,
) -> None:
    if sku is None:
        return
    stmt = select(Product.id).where(
        Product.business_id == business_id,
        Product.sku == sku,
    )
    if exclude_product_id is not None:
        stmt = stmt.where(Product.id != exclude_product_id)
    if db.execute(stmt).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A product with this SKU already exists in this business",
        )


def create_product(
    db: Session,
    business: Business,
    payload: ProductCreate,
) -> Product:
    """Create a product for a business and record initial stock movement if > 0."""
    _ensure_unique_sku(db, business.id, payload.sku)

    product = Product(
        business_id=business.id,
        product_name=payload.product_name,
        description=payload.description,
        category=payload.category,
        sku=payload.sku,
        unit=payload.unit,
        purchase_price=payload.purchase_price,
        selling_price=payload.selling_price,
        current_stock=payload.current_stock,
        low_stock_threshold=payload.low_stock_threshold,
        is_active=payload.is_active,
    )
    db.add(product)
    try:
        db.flush()
        if payload.current_stock > Decimal("0"):
            movement = StockMovement(
                business_id=business.id,
                product_id=product.id,
                movement_type="IN",
                quantity=payload.current_stock,
                previous_quantity=Decimal("0.000"),
                new_quantity=payload.current_stock,
                reason="Initial stock",
                reference_type="initial_stock",
                notes="Initial stock on product creation",
            )
            db.add(movement)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A product with this SKU already exists in this business",
        ) from exc

    db.refresh(product)
    return product


def list_products(
    db: Session,
    business_id: int,
    skip: int = 0,
    limit: int = 50,
    search: str | None = None,
    category: str | None = None,
    is_active: bool | None = None,
) -> tuple[list[Product], int]:
    """List products for a business with pagination, search, and filters."""
    base_stmt = select(Product).where(Product.business_id == business_id)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        base_stmt = base_stmt.where(
            or_(
                Product.product_name.ilike(pattern),
                Product.sku.ilike(pattern),
            )
        )

    if category and category.strip():
        base_stmt = base_stmt.where(
            func.lower(Product.category) == category.strip().lower()
        )

    if is_active is not None:
        base_stmt = base_stmt.where(Product.is_active.is_(is_active))

    count_stmt = select(func.count()).select_from(base_stmt.subquery())
    total = int(db.execute(count_stmt).scalar_one())

    items_stmt = (
        base_stmt.order_by(Product.created_at.desc(), Product.id.desc())
        .offset(skip)
        .limit(limit)
    )
    items = list(db.execute(items_stmt).scalars().all())
    return items, total


def get_product_for_business(
    db: Session,
    business_id: int,
    product_id: int,
) -> Product:
    """Fetch a product scoped strictly to the given business_id."""
    stmt = select(Product).where(
        Product.id == product_id,
        Product.business_id == business_id,
    )
    product = db.execute(stmt).scalar_one_or_none()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )
    return product


def update_product(
    db: Session,
    product: Product,
    payload: ProductUpdate,
) -> Product:
    """Update allowed product fields without modifying stock quantity or business_id."""
    updates = payload.model_dump(exclude_unset=True)
    if "sku" in updates and updates["sku"] is not None:
        _ensure_unique_sku(
            db,
            product.business_id,
            updates["sku"],
            exclude_product_id=product.id,
        )

    for field_name, value in updates.items():
        if value is not None or field_name in {"description", "category", "sku"}:
            setattr(product, field_name, value)

    db.add(product)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A product with this SKU already exists in this business",
        ) from exc

    db.refresh(product)
    return product


def deactivate_product(db: Session, product: Product) -> Product:
    """Soft-delete a product by setting is_active=False while preserving stock history."""
    product.is_active = False
    db.add(product)
    db.commit()
    db.refresh(product)
    return product
