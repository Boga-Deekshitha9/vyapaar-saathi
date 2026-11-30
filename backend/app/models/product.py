from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base

if TYPE_CHECKING:
    from app.models.business import Business
    from app.models.sale_item import SaleItem
    from app.models.stock_movement import StockMovement


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        Index(
            "uq_products_business_sku",
            "business_id",
            "sku",
            unique=True,
            postgresql_where=text("sku IS NOT NULL"),
        ),
        CheckConstraint(
            "purchase_price >= 0", name="ck_products_purchase_price_nonneg"
        ),
        CheckConstraint("selling_price >= 0", name="ck_products_selling_price_nonneg"),
        CheckConstraint("current_stock >= 0", name="ck_products_current_stock_nonneg"),
        CheckConstraint(
            "low_stock_threshold >= 0", name="ck_products_low_stock_threshold_nonneg"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("businesses.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    product_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    sku: Mapped[str | None] = mapped_column(String(100), nullable=True)
    purchase_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    selling_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    current_stock: Mapped[Decimal] = mapped_column(
        Numeric(12, 3),
        default=Decimal("0.000"),
        server_default=text("0"),
        nullable=False,
    )
    low_stock_threshold: Mapped[Decimal] = mapped_column(
        Numeric(12, 3),
        default=Decimal("5.000"),
        server_default=text("5"),
        nullable=False,
    )
    unit: Mapped[str] = mapped_column(
        String(50), default="piece", server_default=text("'piece'"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    business: Mapped[Business] = relationship("Business", back_populates="products")
    stock_movements: Mapped[list[StockMovement]] = relationship(
        "StockMovement", back_populates="product"
    )
    sale_items: Mapped[list[SaleItem]] = relationship(
        "SaleItem", back_populates="product"
    )
