from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base

if TYPE_CHECKING:
    from app.models.business_member import BusinessMember
    from app.models.customer import Customer
    from app.models.expense import Expense
    from app.models.payment import Payment
    from app.models.product import Product
    from app.models.sale import Sale
    from app.models.stock_movement import StockMovement
    from app.models.user import User
    from app.models.voice_request import VoiceRequest


class Business(Base):
    __tablename__ = "businesses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    business_type: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    pincode: Mapped[str | None] = mapped_column(String(20), nullable=True)
    preferred_language: Mapped[str] = mapped_column(
        String(10), default="en", server_default=text("'en'"), nullable=False
    )
    currency: Mapped[str] = mapped_column(
        String(10), default="INR", server_default=text("'INR'"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), index=True, nullable=False
    )
    invoice_sequence: Mapped[int] = mapped_column(
        Integer, default=1, server_default=text("1"), nullable=False
    )
    owner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    owner: Mapped[User] = relationship("User", back_populates="owned_businesses")
    members: Mapped[list[BusinessMember]] = relationship(
        "BusinessMember", back_populates="business"
    )
    products: Mapped[list[Product]] = relationship(
        "Product", back_populates="business"
    )
    stock_movements: Mapped[list[StockMovement]] = relationship(
        "StockMovement", back_populates="business"
    )
    customers: Mapped[list[Customer]] = relationship(
        "Customer", back_populates="business"
    )
    sales: Mapped[list[Sale]] = relationship("Sale", back_populates="business")
    expenses: Mapped[list[Expense]] = relationship(
        "Expense", back_populates="business"
    )
    payments: Mapped[list[Payment]] = relationship(
        "Payment", back_populates="business"
    )
    voice_requests: Mapped[list[VoiceRequest]] = relationship(
        "VoiceRequest", back_populates="business"
    )
