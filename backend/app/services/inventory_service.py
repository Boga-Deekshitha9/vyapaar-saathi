from __future__ import annotations

from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.schemas.stock_movement import (
    InventorySummaryResponse,
    LowStockProductItem,
    StockAdjustRequest,
    StockInRequest,
    StockOutRequest,
)
from app.services.product_service import get_product_for_business


def _lock_active_product(
    db: Session,
    business_id: int,
    product_id: int,
    require_active: bool = True,
) -> Product:
    """Fetch a product scoped to business_id with row locking on PostgreSQL."""
    stmt = select(Product).where(
        Product.id == product_id,
        Product.business_id == business_id,
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    product = db.execute(stmt).scalar_one_or_none()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )
    if require_active and not product.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive products cannot receive stock operations",
        )
    return product


def deduct_stock_in_transaction(
    db: Session,
    business_id: int,
    product_id: int,
    quantity: Decimal,
    reason: str,
    reference_type: str,
    reference_id: int | None = None,
    reference_number: str | None = None,
    notes: str | None = None,
) -> tuple[Product, StockMovement]:
    """Atomically deduct stock within an active transaction without committing."""
    product = _lock_active_product(db, business_id, product_id, require_active=True)
    previous_qty = Decimal(product.current_stock)

    if previous_qty < quantity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient stock available for '{product.product_name}'",
        )

    result = db.execute(
        update(Product)
        .where(
            Product.id == product.id,
            Product.business_id == business_id,
            Product.current_stock >= quantity,
        )
        .values(current_stock=Product.current_stock - quantity)
    )
    if result.rowcount != 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient stock available for '{product.product_name}'",
        )

    new_qty = previous_qty - quantity
    movement = StockMovement(
        business_id=business_id,
        product_id=product.id,
        movement_type="OUT",
        quantity=quantity,
        previous_quantity=previous_qty,
        new_quantity=new_qty,
        reason=reason,
        reference_number=reference_number,
        reference_type=reference_type,
        reference_id=reference_id,
        notes=notes,
    )
    db.add(movement)
    return product, movement


def restore_stock_in_transaction(
    db: Session,
    business_id: int,
    product_id: int,
    quantity: Decimal,
    reason: str,
    reference_type: str,
    reference_id: int | None = None,
    reference_number: str | None = None,
    notes: str | None = None,
    allow_inactive: bool = True,
) -> tuple[Product, StockMovement]:
    """Atomically add/restore stock within an active transaction without committing."""
    product = _lock_active_product(
        db, business_id, product_id, require_active=not allow_inactive
    )
    previous_qty = Decimal(product.current_stock)
    new_qty = previous_qty + quantity

    db.execute(
        update(Product)
        .where(Product.id == product.id, Product.business_id == business_id)
        .values(current_stock=Product.current_stock + quantity)
    )

    movement = StockMovement(
        business_id=business_id,
        product_id=product.id,
        movement_type="IN",
        quantity=quantity,
        previous_quantity=previous_qty,
        new_quantity=new_qty,
        reason=reason,
        reference_number=reference_number,
        reference_type=reference_type,
        reference_id=reference_id,
        notes=notes,
    )
    db.add(movement)
    return product, movement


def add_stock(
    db: Session,
    business_id: int,
    product_id: int,
    payload: StockInRequest,
) -> tuple[Product, StockMovement]:
    """Atomically increase product stock and record an IN StockMovement."""
    product = _lock_active_product(db, business_id, product_id)
    previous_qty = Decimal(product.current_stock)
    new_qty = previous_qty + payload.quantity

    db.execute(
        update(Product)
        .where(Product.id == product.id, Product.business_id == business_id)
        .values(current_stock=Product.current_stock + payload.quantity)
    )

    movement = StockMovement(
        business_id=business_id,
        product_id=product.id,
        movement_type="IN",
        quantity=payload.quantity,
        previous_quantity=previous_qty,
        new_quantity=new_qty,
        reason=payload.reason or "Stock added",
        reference_number=payload.reference_number,
        reference_type="manual_stock_in",
        notes=payload.notes,
    )
    db.add(movement)
    db.commit()
    db.refresh(product)
    db.refresh(movement)
    return product, movement


def remove_stock(
    db: Session,
    business_id: int,
    product_id: int,
    payload: StockOutRequest,
) -> tuple[Product, StockMovement]:
    """Atomically decrease product stock (preventing negative stock) and record OUT movement."""
    product = _lock_active_product(db, business_id, product_id)
    previous_qty = Decimal(product.current_stock)

    if previous_qty < payload.quantity:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Insufficient stock available",
        )

    result = db.execute(
        update(Product)
        .where(
            Product.id == product.id,
            Product.business_id == business_id,
            Product.current_stock >= payload.quantity,
        )
        .values(current_stock=Product.current_stock - payload.quantity)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Insufficient stock available",
        )

    new_qty = previous_qty - payload.quantity
    movement = StockMovement(
        business_id=business_id,
        product_id=product.id,
        movement_type="OUT",
        quantity=payload.quantity,
        previous_quantity=previous_qty,
        new_quantity=new_qty,
        reason=payload.reason,
        reference_number=payload.reference_number,
        reference_type="manual_stock_out",
        notes=payload.notes,
    )
    db.add(movement)
    db.commit()
    db.refresh(product)
    db.refresh(movement)
    return product, movement


def adjust_stock(
    db: Session,
    business_id: int,
    product_id: int,
    payload: StockAdjustRequest,
) -> tuple[Product, StockMovement]:
    """Atomically set product stock to adjusted_quantity and record ADJUSTMENT movement."""
    product = _lock_active_product(db, business_id, product_id)
    previous_qty = Decimal(product.current_stock)
    new_qty = payload.adjusted_quantity
    delta = abs(new_qty - previous_qty)

    db.execute(
        update(Product)
        .where(Product.id == product.id, Product.business_id == business_id)
        .values(current_stock=new_qty)
    )

    movement = StockMovement(
        business_id=business_id,
        product_id=product.id,
        movement_type="ADJUSTMENT",
        quantity=delta,
        previous_quantity=previous_qty,
        new_quantity=new_qty,
        reason=payload.reason,
        reference_number=payload.reference_number,
        reference_type="manual_adjustment",
        notes=payload.notes,
    )
    db.add(movement)
    db.commit()
    db.refresh(product)
    db.refresh(movement)
    return product, movement


def list_stock_movements(
    db: Session,
    business_id: int,
    product_id: int,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[StockMovement], int]:
    """Return newest-first paginated stock movement history for a business product."""
    get_product_for_business(db, business_id, product_id)

    base_stmt = select(StockMovement).where(
        StockMovement.business_id == business_id,
        StockMovement.product_id == product_id,
    )
    total = int(
        db.execute(
            select(func.count()).select_from(base_stmt.subquery())
        ).scalar_one()
    )
    items_stmt = (
        base_stmt.order_by(
            StockMovement.created_at.desc(), StockMovement.id.desc()
        )
        .offset(skip)
        .limit(limit)
    )
    items = list(db.execute(items_stmt).scalars().all())
    return items, total


def get_inventory_summary(
    db: Session,
    business_id: int,
) -> InventorySummaryResponse:
    """Compute aggregate inventory counts and Decimal purchase valuation."""
    stmt = select(Product).where(
        Product.business_id == business_id,
        Product.is_active.is_(True),
    )
    products = list(db.execute(stmt).scalars().all())

    total_active = len(products)
    total_units = Decimal("0.000")
    zero_stock_count = 0
    low_stock_count = 0
    total_purchase_value = Decimal("0.00")

    for product in products:
        qty = Decimal(product.current_stock)
        threshold = Decimal(product.low_stock_threshold)
        price = Decimal(product.purchase_price)

        total_units += qty
        if qty == Decimal("0"):
            zero_stock_count += 1
        if qty <= threshold:
            low_stock_count += 1
        total_purchase_value += price * qty

    return InventorySummaryResponse(
        total_active_products=total_active,
        total_units_in_stock=total_units.quantize(Decimal("0.001")),
        zero_stock_products=zero_stock_count,
        low_stock_products=low_stock_count,
        total_inventory_purchase_value=total_purchase_value.quantize(
            Decimal("0.01")
        ),
    )


def get_low_stock_products(
    db: Session,
    business_id: int,
    out_of_stock_only: bool = False,
) -> list[LowStockProductItem]:
    """Return active products at or below minimum stock threshold (or out of stock)."""
    stmt = select(Product).where(
        Product.business_id == business_id,
        Product.is_active.is_(True),
    )
    if out_of_stock_only:
        stmt = stmt.where(Product.current_stock == Decimal("0"))
    else:
        stmt = stmt.where(Product.current_stock <= Product.low_stock_threshold)

    stmt = stmt.order_by(
        Product.current_stock.asc(), Product.product_name.asc()
    )
    products = list(db.execute(stmt).scalars().all())
    return [
        LowStockProductItem(
            product_id=p.id,
            product_name=p.product_name,
            available_quantity=p.current_stock,
            minimum_stock_threshold=p.low_stock_threshold,
            unit=p.unit,
            category=p.category,
            is_out_of_stock=(Decimal(p.current_stock) == Decimal("0")),
        )
        for p in products
    ]
