from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.payment import Payment
from app.models.sale import Sale
from app.schemas.payment import SalePaymentCreate


def derive_payment_status(total_amount: Decimal, amount_paid: Decimal) -> str:
    """Derive consistent payment status from total_amount and amount_paid."""
    if total_amount == Decimal("0.00") or amount_paid >= total_amount:
        return "paid"
    if amount_paid > Decimal("0.00"):
        return "partially_paid"
    return "unpaid"


def record_sale_payment(
    db: Session,
    business_id: int,
    sale_id: int,
    payload: SalePaymentCreate,
) -> Payment:
    """Record a payment against an existing non-cancelled sale atomically."""
    stmt = select(Sale).where(
        Sale.id == sale_id,
        Sale.business_id == business_id,
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    sale = db.execute(stmt).scalar_one_or_none()
    if sale is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sale not found",
        )
    if sale.sale_status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot record payment for a cancelled sale",
        )

    balance_due = Decimal(sale.balance_due)
    if payload.amount > balance_due:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment amount exceeds remaining balance due",
        )

    payment = Payment(
        business_id=business_id,
        sale_id=sale.id,
        amount=payload.amount,
        payment_method=payload.payment_method,
        payment_date=payload.payment_date or datetime.now(timezone.utc),
        reference_number=payload.reference_number,
        notes=payload.notes,
    )
    db.add(payment)

    new_amount_paid = Decimal(sale.amount_paid) + payload.amount
    sale.amount_paid = new_amount_paid
    sale.balance_due = Decimal(sale.total_amount) - new_amount_paid
    sale.payment_status = derive_payment_status(
        Decimal(sale.total_amount), new_amount_paid
    )
    db.add(sale)
    db.commit()
    db.refresh(payment)
    return payment


def list_sale_payments(
    db: Session,
    business_id: int,
    sale_id: int,
) -> list[Payment]:
    """List all payment records for a business-scoped sale."""
    sale_exists = db.execute(
        select(Sale.id).where(
            Sale.id == sale_id,
            Sale.business_id == business_id,
        )
    ).first()
    if sale_exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sale not found",
        )

    stmt = (
        select(Payment)
        .where(
            Payment.business_id == business_id,
            Payment.sale_id == sale_id,
        )
        .order_by(Payment.payment_date.desc(), Payment.id.desc())
    )
    return list(db.execute(stmt).scalars().all())
