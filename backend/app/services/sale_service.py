from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.models.business import Business
from app.models.customer import Customer
from app.models.payment import Payment
from app.models.sale import Sale
from app.models.sale_item import SaleItem
from app.models.user import User
from app.schemas.invoice import (
    InvoiceBusinessInfo,
    InvoiceCustomerInfo,
    InvoiceItem,
    InvoiceResponse,
)
from app.schemas.sale import SaleCancelRequest, SaleCreate, SalesSummaryResponse
from app.services.inventory_service import (
    deduct_stock_in_transaction,
    restore_stock_in_transaction,
)
from app.services.payment_service import derive_payment_status

CENT = Decimal("0.01")


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _generate_invoice_number(db: Session, business_id: int) -> str:
    """Atomically allocate the next unique invoice number for a business."""
    stmt = select(Business).where(Business.id == business_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    business = db.execute(stmt).scalar_one()
    seq = business.invoice_sequence
    db.execute(
        update(Business)
        .where(Business.id == business_id)
        .values(invoice_sequence=Business.invoice_sequence + 1)
    )
    return f"INV-{seq:06d}"


def create_sale(
    db: Session,
    business: Business,
    current_user: User,
    payload: SaleCreate,
    *,
    commit: bool = True,
) -> Sale:
    """Create a sale atomically, optionally leaving commit to the caller."""
    try:
        return _create_sale_in_transaction(
            db, business, current_user, payload, commit=commit
        )
    except Exception:
        db.rollback()
        raise


def _create_sale_in_transaction(
    db: Session,
    business: Business,
    current_user: User,
    payload: SaleCreate,
    *,
    commit: bool = True,
) -> Sale:
    if payload.customer_id is not None:
        customer = db.execute(
            select(Customer).where(
                Customer.id == payload.customer_id,
                Customer.business_id == business.id,
            )
        ).scalar_one_or_none()
        if customer is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Customer not found for this business",
            )
        if not customer.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Inactive customer cannot be selected for new sales",
            )

    invoice_number = _generate_invoice_number(db, business.id)

    # Sort items by product_id to maintain consistent lock ordering across concurrent sales
    sorted_items = sorted(payload.items, key=lambda item: item.product_id)

    subtotal = Decimal("0.00")
    total_item_discounts = Decimal("0.00")
    total_item_taxes = Decimal("0.00")
    sale_items_to_create: list[SaleItem] = []

    for item in sorted_items:
        product, _ = deduct_stock_in_transaction(
            db=db,
            business_id=business.id,
            product_id=item.product_id,
            quantity=item.quantity,
            reason=f"Sale {invoice_number}",
            reference_type="sale",
            reference_number=invoice_number,
        )

        # Use the explicitly supplied transaction price when present; otherwise
        # preserve the existing catalogue-price behaviour.
        selected_unit_price = (
            item.unit_selling_price
            if item.unit_selling_price is not None
            else Decimal(product.selling_price)
        )
        unit_price = _q2(Decimal(selected_unit_price))
        purchase_price = _q2(Decimal(product.purchase_price))
        gross_line = _q2(unit_price * item.quantity)

        if item.discount_amount > gross_line:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Item discount exceeds line subtotal for '{product.product_name}'",
            )

        line_total = _q2(gross_line - item.discount_amount + item.tax_amount)

        subtotal += gross_line
        total_item_discounts += item.discount_amount
        total_item_taxes += item.tax_amount

        sale_items_to_create.append(
            SaleItem(
                product_id=product.id,
                product_name_snapshot=product.product_name,
                unit_snapshot=product.unit,
                quantity=item.quantity,
                unit_price=unit_price,
                purchase_price_at_sale=purchase_price,
                discount_amount=_q2(item.discount_amount),
                tax_amount=_q2(item.tax_amount),
                line_total=line_total,
            )
        )

    net_after_item_discounts = subtotal - total_item_discounts
    if payload.discount_amount > net_after_item_discounts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Overall discount cannot exceed subtotal after item discounts",
        )

    total_discount = _q2(total_item_discounts + payload.discount_amount)
    total_tax = _q2(total_item_taxes + payload.tax_amount)
    grand_total = _q2(subtotal - total_discount + total_tax)

    if payload.amount_paid > grand_total:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Amount paid cannot exceed grand total",
        )

    amount_paid = _q2(payload.amount_paid)
    balance_due = _q2(grand_total - amount_paid)
    payment_status = derive_payment_status(grand_total, amount_paid)
    sale_timestamp = payload.sale_date or datetime.now(timezone.utc)

    sale = Sale(
        business_id=business.id,
        customer_id=payload.customer_id,
        created_by_user_id=current_user.id,
        invoice_number=invoice_number,
        subtotal=_q2(subtotal),
        discount_amount=total_discount,
        tax_amount=total_tax,
        total_amount=grand_total,
        amount_paid=amount_paid,
        balance_due=balance_due,
        payment_status=payment_status,
        sale_status="completed",
        notes=payload.notes,
        sale_date=sale_timestamp,
    )
    db.add(sale)
    db.flush()

    for sale_item in sale_items_to_create:
        sale_item.sale_id = sale.id
        db.add(sale_item)

    if amount_paid > Decimal("0.00"):
        payment = Payment(
            business_id=business.id,
            sale_id=sale.id,
            amount=amount_paid,
            payment_method=payload.payment_method,
            payment_date=sale_timestamp,
            reference_number=payload.payment_reference,
            notes="Initial payment at sale creation",
        )
        db.add(payment)

    db.flush()
    if commit:
        db.commit()
    return get_sale_for_business(db, business.id, sale.id)


def list_sales(
    db: Session,
    business_id: int,
    skip: int = 0,
    limit: int = 50,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    invoice_search: str | None = None,
    customer_id: int | None = None,
    payment_status: str | None = None,
) -> tuple[list[Sale], int]:
    """List sales for a business with pagination and filters, newest first."""
    base_stmt = select(Sale).where(Sale.business_id == business_id)

    if start_date is not None:
        base_stmt = base_stmt.where(Sale.sale_date >= start_date)
    if end_date is not None:
        base_stmt = base_stmt.where(Sale.sale_date <= end_date)
    if invoice_search and invoice_search.strip():
        base_stmt = base_stmt.where(
            Sale.invoice_number.ilike(f"%{invoice_search.strip()}%")
        )
    if customer_id is not None:
        base_stmt = base_stmt.where(Sale.customer_id == customer_id)
    if payment_status and payment_status.strip():
        base_stmt = base_stmt.where(
            Sale.payment_status == payment_status.strip().lower()
        )

    total = int(
        db.execute(
            select(func.count()).select_from(base_stmt.subquery())
        ).scalar_one()
    )

    items_stmt = (
        base_stmt.options(
            selectinload(Sale.customer),
            selectinload(Sale.items),
            selectinload(Sale.payments),
        )
        .order_by(Sale.sale_date.desc(), Sale.id.desc())
        .offset(skip)
        .limit(limit)
    )
    items = list(db.execute(items_stmt).scalars().all())
    return items, total


def get_sale_for_business(
    db: Session,
    business_id: int,
    sale_id: int,
) -> Sale:
    """Fetch a sale with customer, items, and payments scoped to business_id."""
    stmt = (
        select(Sale)
        .options(
            selectinload(Sale.customer),
            selectinload(Sale.items),
            selectinload(Sale.payments),
        )
        .where(Sale.id == sale_id, Sale.business_id == business_id)
    )
    sale = db.execute(stmt).scalar_one_or_none()
    if sale is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sale not found",
        )
    return sale


def cancel_sale(
    db: Session,
    business_id: int,
    sale_id: int,
    payload: SaleCancelRequest,
) -> Sale:
    """Cancel a completed sale, restore inventory, and preserve payment/sale history."""
    stmt = (
        select(Sale)
        .options(selectinload(Sale.items))
        .where(Sale.id == sale_id, Sale.business_id == business_id)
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
            detail="Sale is already cancelled",
        )

    for item in sorted(sale.items, key=lambda x: x.product_id):
        restore_stock_in_transaction(
            db=db,
            business_id=business_id,
            product_id=item.product_id,
            quantity=Decimal(item.quantity),
            reason=f"Sale cancelled: {payload.reason}",
            reference_type="sale_cancellation",
            reference_id=sale.id,
            reference_number=sale.invoice_number,
            allow_inactive=True,
        )

    sale.sale_status = "cancelled"
    sale.cancelled_at = datetime.now(timezone.utc)
    sale.cancellation_reason = payload.reason
    sale.balance_due = Decimal("0.00")
    db.add(sale)
    db.commit()
    return get_sale_for_business(db, business_id, sale.id)


def _resolve_date_range(
    period: str | None,
    start_date: datetime | None,
    end_date: datetime | None,
) -> tuple[datetime | None, datetime | None]:
    if period is None:
        return start_date, end_date

    now = datetime.now(timezone.utc)
    today_start = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
    normalized = period.strip().lower()
    if normalized == "today":
        return today_start, now
    if normalized == "this_week":
        week_start = today_start - timedelta(days=now.weekday())
        return week_start, now
    if normalized == "this_month":
        month_start = today_start.replace(day=1)
        return month_start, now
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="period must be one of: 'today', 'this_week', 'this_month'",
    )


def get_sales_summary(
    db: Session,
    business_id: int,
    period: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> SalesSummaryResponse:
    """Compute sales, collections, COGS, and gross profit excluding cancelled sales."""
    resolved_start, resolved_end = _resolve_date_range(
        period, start_date, end_date
    )

    stmt = (
        select(Sale)
        .options(selectinload(Sale.items))
        .where(
            Sale.business_id == business_id,
            Sale.sale_status == "completed",
        )
    )
    if resolved_start is not None:
        stmt = stmt.where(Sale.sale_date >= resolved_start)
    if resolved_end is not None:
        stmt = stmt.where(Sale.sale_date <= resolved_end)

    sales = list(db.execute(stmt).scalars().all())

    total_revenue = Decimal("0.00")
    total_collected = Decimal("0.00")
    total_pending = Decimal("0.00")
    total_discounts = Decimal("0.00")
    total_tax = Decimal("0.00")
    total_cogs = Decimal("0.00")

    for sale in sales:
        total_revenue += Decimal(sale.total_amount)
        total_collected += Decimal(sale.amount_paid)
        total_pending += Decimal(sale.balance_due)
        total_discounts += Decimal(sale.discount_amount)
        total_tax += Decimal(sale.tax_amount)
        for item in sale.items:
            total_cogs += Decimal(item.purchase_price_at_sale) * Decimal(
                item.quantity
            )

    total_revenue = _q2(total_revenue)
    total_tax = _q2(total_tax)
    total_cogs = _q2(total_cogs)
    net_revenue_excl_tax = total_revenue - total_tax
    gross_profit = _q2(net_revenue_excl_tax - total_cogs)

    return SalesSummaryResponse(
        total_sales=len(sales),
        total_sales_revenue=total_revenue,
        total_amount_collected=_q2(total_collected),
        total_pending_amount=_q2(total_pending),
        total_discounts=_q2(total_discounts),
        total_tax_collected=total_tax,
        total_cost_of_goods_sold=total_cogs,
        gross_profit=gross_profit,
    )


def get_sale_invoice(
    db: Session,
    business: Business,
    sale_id: int,
) -> InvoiceResponse:
    """Build a structured JSON invoice for a business-scoped sale."""
    sale = get_sale_for_business(db, business.id, sale_id)

    customer_info = (
        InvoiceCustomerInfo.model_validate(sale.customer)
        if sale.customer is not None
        else None
    )
    invoice_items = [
        InvoiceItem(
            product_id=item.product_id,
            description=item.product_name_snapshot or f"Product #{item.product_id}",
            unit=item.unit_snapshot,
            quantity=item.quantity,
            unit_price=item.unit_price,
            discount_amount=item.discount_amount,
            tax_amount=item.tax_amount,
            line_total=item.line_total,
        )
        for item in sale.items
    ]

    return InvoiceResponse(
        sale_id=sale.id,
        invoice_number=sale.invoice_number,
        invoice_date=sale.sale_date,
        sale_status=sale.sale_status,
        payment_status=sale.payment_status,
        business=InvoiceBusinessInfo.model_validate(business),
        customer=customer_info,
        items=invoice_items,
        subtotal=sale.subtotal,
        discount_amount=sale.discount_amount,
        tax_amount=sale.tax_amount,
        grand_total=sale.total_amount,
        amount_paid=sale.amount_paid,
        balance_due=sale.balance_due,
        notes=sale.notes,
    )
