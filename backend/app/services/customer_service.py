from __future__ import annotations

import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.customer import Customer
from app.models.payment import Payment
from app.models.sale import Sale
from app.schemas.customer import (
    CustomerBalanceResponse,
    CustomerCreate,
    CustomerDetailResponse,
    CustomerListItem,
    CustomerPaymentEntry,
    CustomerPurchaseHistoryEntry,
    CustomerPurchaseItem,
    CustomerSummaryResponse,
    CustomerUpdate,
    TopCustomerItem,
)
from app.services.sale_service import _resolve_date_range

CENT = Decimal("0.01")


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _phone_digits(phone: str | None) -> str:
    if not phone:
        return ""
    return re.sub(r"\D", "", phone)


def _check_duplicate_customer(
    db: Session,
    business_id: int,
    customer_name: str,
    phone: str | None,
    email: str | None,
    exclude_customer_id: int | None = None,
) -> None:
    """Prevent accidental duplicate customers within the same business."""
    if not phone and not email:
        return

    stmt = select(Customer).where(
        Customer.business_id == business_id,
        func.lower(Customer.customer_name) == customer_name.strip().lower(),
    )
    if exclude_customer_id is not None:
        stmt = stmt.where(Customer.id != exclude_customer_id)

    candidates = list(db.execute(stmt).scalars().all())
    target_digits = _phone_digits(phone)
    target_email = email.strip().lower() if email else None

    for existing in candidates:
        if target_digits and _phone_digits(existing.phone) == target_digits:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A customer with matching name and phone already exists in this business",
            )
        if target_email and existing.email and existing.email.lower() == target_email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A customer with matching name and email already exists in this business",
            )


def create_customer(
    db: Session,
    business_id: int,
    payload: CustomerCreate,
) -> Customer:
    """Create a new customer scoped to business_id."""
    _check_duplicate_customer(
        db,
        business_id=business_id,
        customer_name=payload.customer_name,
        phone=payload.phone,
        email=payload.email,
    )

    customer = Customer(
        business_id=business_id,
        customer_name=payload.customer_name,
        phone=payload.phone,
        email=payload.email,
        address=payload.address,
        city=payload.city,
        state=payload.state,
        pincode=payload.pincode,
        notes=payload.notes,
        is_active=True,
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def get_customer_for_business(
    db: Session,
    business_id: int,
    customer_id: int,
) -> Customer:
    """Fetch a customer strictly scoped to business_id."""
    stmt = select(Customer).where(
        Customer.id == customer_id,
        Customer.business_id == business_id,
    )
    customer = db.execute(stmt).scalar_one_or_none()
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )
    return customer


def list_customers(
    db: Session,
    business_id: int,
    skip: int = 0,
    limit: int = 50,
    search: str | None = None,
    is_active: bool | None = None,
    sort_by: str = "recent",
) -> tuple[list[CustomerListItem], int]:
    """List business customers with search, active filter, sorting, and sales summaries."""
    base_stmt = select(Customer).where(Customer.business_id == business_id)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        base_stmt = base_stmt.where(
            or_(
                Customer.customer_name.ilike(pattern),
                Customer.phone.ilike(pattern),
                Customer.email.ilike(pattern),
            )
        )

    if is_active is not None:
        base_stmt = base_stmt.where(Customer.is_active.is_(is_active))

    total = int(
        db.execute(
            select(func.count()).select_from(base_stmt.subquery())
        ).scalar_one()
    )

    if sort_by == "name":
        order_clauses = (
            func.lower(Customer.customer_name).asc(),
            Customer.id.asc(),
        )
    else:
        order_clauses = (Customer.created_at.desc(), Customer.id.desc())

    customers = list(
        db.execute(
            base_stmt.order_by(*order_clauses).offset(skip).limit(limit)
        )
        .scalars()
        .all()
    )

    if not customers:
        return [], total

    customer_ids = [c.id for c in customers]
    sales_rows = list(
        db.execute(
            select(Sale).where(
                Sale.business_id == business_id,
                Sale.customer_id.in_(customer_ids),
                Sale.sale_status == "completed",
            )
        )
        .scalars()
        .all()
    )

    stats_by_cust: dict[int, dict[str, object]] = {
        cid: {
            "count": 0,
            "total": Decimal("0.00"),
            "balance": Decimal("0.00"),
        }
        for cid in customer_ids
    }
    for sale in sales_rows:
        if sale.customer_id is None:
            continue
        bucket = stats_by_cust[sale.customer_id]
        bucket["count"] = int(bucket["count"]) + 1  # type: ignore[arg-type]
        bucket["total"] = Decimal(bucket["total"]) + Decimal(sale.total_amount)  # type: ignore[arg-type]
        bucket["balance"] = Decimal(bucket["balance"]) + Decimal(sale.balance_due)  # type: ignore[arg-type]

    items: list[CustomerListItem] = []
    for cust in customers:
        bucket = stats_by_cust[cust.id]
        base = CustomerListItem.model_validate(cust)
        base.total_completed_sales = int(bucket["count"])  # type: ignore[arg-type]
        base.total_purchase_value = _q2(Decimal(bucket["total"]))  # type: ignore[arg-type]
        base.total_outstanding_balance = _q2(Decimal(bucket["balance"]))  # type: ignore[arg-type]
        items.append(base)

    return items, total


def get_customer_detail(
    db: Session,
    business_id: int,
    customer_id: int,
) -> CustomerDetailResponse:
    """Return customer profile plus completed sales & balance metrics."""
    customer = get_customer_for_business(db, business_id, customer_id)

    completed_sales = list(
        db.execute(
            select(Sale)
            .where(
                Sale.business_id == business_id,
                Sale.customer_id == customer.id,
                Sale.sale_status == "completed",
            )
            .order_by(Sale.sale_date.desc())
        )
        .scalars()
        .all()
    )

    total_purchase = sum(
        (Decimal(s.total_amount) for s in completed_sales), Decimal("0.00")
    )
    total_paid = sum(
        (Decimal(s.amount_paid) for s in completed_sales), Decimal("0.00")
    )
    total_balance = sum(
        (Decimal(s.balance_due) for s in completed_sales), Decimal("0.00")
    )
    recent_date = completed_sales[0].sale_date if completed_sales else None

    detail = CustomerDetailResponse(
        id=customer.id,
        business_id=customer.business_id,
        customer_name=customer.customer_name,
        phone=customer.phone,
        email=customer.email,
        address=customer.address,
        city=customer.city,
        state=customer.state,
        pincode=customer.pincode,
        notes=customer.notes,
        is_active=customer.is_active,
        created_at=customer.created_at,
        updated_at=customer.updated_at,
        total_completed_sales=len(completed_sales),
        total_purchase_value=_q2(total_purchase),
        total_amount_paid=_q2(total_paid),
        total_outstanding_balance=_q2(total_balance),
        most_recent_purchase_date=recent_date,
    )
    return detail


def update_customer(
    db: Session,
    business_id: int,
    customer_id: int,
    payload: CustomerUpdate,
) -> Customer:
    """Update allowed fields on a business-scoped customer."""
    customer = get_customer_for_business(db, business_id, customer_id)
    updates = payload.model_dump(exclude_unset=True)

    new_name = updates.get("customer_name", customer.customer_name)
    new_phone = updates.get("phone", customer.phone)
    new_email = updates.get("email", customer.email)
    _check_duplicate_customer(
        db,
        business_id=business_id,
        customer_name=new_name,
        phone=new_phone,
        email=new_email,
        exclude_customer_id=customer.id,
    )

    for field_name, value in updates.items():
        if value is not None or field_name in {
            "phone",
            "email",
            "address",
            "city",
            "state",
            "pincode",
            "notes",
        }:
            setattr(customer, field_name, value)

    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def deactivate_customer(
    db: Session,
    business_id: int,
    customer_id: int,
) -> Customer:
    """Soft-deactivate a customer while preserving all historical sales and payments."""
    customer = get_customer_for_business(db, business_id, customer_id)
    customer.is_active = False
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def reactivate_customer(
    db: Session,
    business_id: int,
    customer_id: int,
) -> Customer:
    """Reactivate an inactive customer."""
    customer = get_customer_for_business(db, business_id, customer_id)
    customer.is_active = True
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def get_customer_purchase_history(
    db: Session,
    business_id: int,
    customer_id: int,
    skip: int = 0,
    limit: int = 50,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    include_cancelled: bool = False,
) -> tuple[list[CustomerPurchaseHistoryEntry], int]:
    """Return newest-first paginated purchase history with item snapshots."""
    get_customer_for_business(db, business_id, customer_id)

    base_stmt = select(Sale).where(
        Sale.business_id == business_id,
        Sale.customer_id == customer_id,
    )
    if not include_cancelled:
        base_stmt = base_stmt.where(Sale.sale_status == "completed")
    if start_date is not None:
        base_stmt = base_stmt.where(Sale.sale_date >= start_date)
    if end_date is not None:
        base_stmt = base_stmt.where(Sale.sale_date <= end_date)

    total = int(
        db.execute(
            select(func.count()).select_from(base_stmt.subquery())
        ).scalar_one()
    )

    sales = list(
        db.execute(
            base_stmt.options(selectinload(Sale.items))
            .order_by(Sale.sale_date.desc(), Sale.id.desc())
            .offset(skip)
            .limit(limit)
        )
        .scalars()
        .all()
    )

    entries: list[CustomerPurchaseHistoryEntry] = []
    for sale in sales:
        entries.append(
            CustomerPurchaseHistoryEntry(
                sale_id=sale.id,
                invoice_number=sale.invoice_number,
                sale_date=sale.sale_date,
                sale_status=sale.sale_status,
                items=[
                    CustomerPurchaseItem(
                        product_id=item.product_id,
                        product_name=item.product_name_snapshot
                        or f"Product #{item.product_id}",
                        unit=item.unit_snapshot,
                        quantity=item.quantity,
                        unit_selling_price=item.unit_price,
                        discount_amount=item.discount_amount,
                        tax_amount=item.tax_amount,
                        line_total=item.line_total,
                    )
                    for item in sale.items
                ],
                sale_total=sale.total_amount,
                amount_paid=sale.amount_paid,
                balance_due=sale.balance_due,
                payment_status=sale.payment_status,
            )
        )

    return entries, total


def get_customer_balance(
    db: Session,
    business_id: int,
    customer_id: int,
) -> CustomerBalanceResponse:
    """Compute customer balance directly from Sale and Payment records."""
    get_customer_for_business(db, business_id, customer_id)

    sales = list(
        db.execute(
            select(Sale)
            .options(selectinload(Sale.payments))
            .where(
                Sale.business_id == business_id,
                Sale.customer_id == customer_id,
            )
        )
        .scalars()
        .all()
    )

    completed_sale_value = Decimal("0.00")
    successful_payments = Decimal("0.00")
    cancelled_payments = Decimal("0.00")
    unpaid_count = 0
    partial_count = 0
    paid_count = 0
    cancelled_count = 0

    for sale in sales:
        sale_payments_sum = sum(
            (Decimal(p.amount) for p in sale.payments), Decimal("0.00")
        )
        if sale.sale_status == "cancelled":
            cancelled_count += 1
            cancelled_payments += sale_payments_sum
            continue

        completed_sale_value += Decimal(sale.total_amount)
        successful_payments += sale_payments_sum
        if sale.payment_status == "unpaid":
            unpaid_count += 1
        elif sale.payment_status == "partially_paid":
            partial_count += 1
        elif sale.payment_status == "paid":
            paid_count += 1

    outstanding = max(
        Decimal("0.00"), completed_sale_value - successful_payments
    )

    return CustomerBalanceResponse(
        customer_id=customer_id,
        total_completed_sale_value=_q2(completed_sale_value),
        total_successful_payments=_q2(successful_payments),
        total_outstanding_balance=_q2(outstanding),
        unpaid_invoices_count=unpaid_count,
        partially_paid_invoices_count=partial_count,
        fully_paid_invoices_count=paid_count,
        cancelled_sales_count=cancelled_count,
        cancelled_sales_payments_total=_q2(cancelled_payments),
    )


def get_customer_payments(
    db: Session,
    business_id: int,
    customer_id: int,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[CustomerPaymentEntry], int]:
    """List paginated payments linked to a specific customer's sales."""
    get_customer_for_business(db, business_id, customer_id)

    base_stmt = (
        select(Payment, Sale)
        .join(Sale, Payment.sale_id == Sale.id)
        .where(
            Payment.business_id == business_id,
            Sale.business_id == business_id,
            Sale.customer_id == customer_id,
        )
    )

    total = int(
        db.execute(
            select(func.count()).select_from(base_stmt.subquery())
        ).scalar_one()
    )

    rows = db.execute(
        base_stmt.order_by(Payment.payment_date.desc(), Payment.id.desc())
        .offset(skip)
        .limit(limit)
    ).all()

    entries = [
        CustomerPaymentEntry(
            payment_id=payment.id,
            sale_id=sale.id,
            invoice_number=sale.invoice_number,
            sale_status=sale.sale_status,
            payment_amount=payment.amount,
            payment_method=payment.payment_method,
            payment_date=payment.payment_date,
            reference_number=payment.reference_number,
            notes=payment.notes,
        )
        for payment, sale in rows
    ]
    return entries, total


def get_customers_summary(
    db: Session,
    business_id: int,
    period: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> CustomerSummaryResponse:
    """Compute customer insights and summary for a business."""
    resolved_start, resolved_end = _resolve_date_range(
        period, start_date, end_date
    )

    all_customers = list(
        db.execute(
            select(Customer).where(Customer.business_id == business_id)
        )
        .scalars()
        .all()
    )
    active_customers = [c for c in all_customers if c.is_active]

    new_customers_count = 0
    for cust in all_customers:
        created = cust.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=resolved_start.tzinfo) if resolved_start else created
        in_start = resolved_start is None or created >= resolved_start
        in_end = resolved_end is None or created <= resolved_end
        if in_start and in_end:
            new_customers_count += 1

    completed_sales = list(
        db.execute(
            select(Sale).where(
                Sale.business_id == business_id,
                Sale.customer_id.is_not(None),
                Sale.sale_status == "completed",
            )
        )
        .scalars()
        .all()
    )

    sales_by_cust: dict[int, list[Sale]] = {}
    for sale in completed_sales:
        assert sale.customer_id is not None
        sales_by_cust.setdefault(sale.customer_id, []).append(sale)

    customers_with_purchases = len(sales_by_cust)
    repeat_customers = sum(1 for s_list in sales_by_cust.values() if len(s_list) >= 2)

    customers_with_outstanding = 0
    total_outstanding = Decimal("0.00")
    for s_list in sales_by_cust.values():
        cust_balance = sum(
            (Decimal(s.balance_due) for s in s_list), Decimal("0.00")
        )
        if cust_balance > Decimal("0.00"):
            customers_with_outstanding += 1
            total_outstanding += cust_balance

    no_purchases_count = sum(
        1 for c in active_customers if c.id not in sales_by_cust
    )

    return CustomerSummaryResponse(
        total_active_customers=len(active_customers),
        new_customers=new_customers_count,
        customers_with_completed_purchases=customers_with_purchases,
        customers_with_outstanding_balances=customers_with_outstanding,
        total_customer_outstanding_amount=_q2(total_outstanding),
        repeat_customers=repeat_customers,
        customers_with_no_purchases=no_purchases_count,
    )


def get_top_customers(
    db: Session,
    business_id: int,
    skip: int = 0,
    limit: int = 20,
    period: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> tuple[list[TopCustomerItem], int]:
    """Return customers ranked by completed purchase value."""
    resolved_start, resolved_end = _resolve_date_range(
        period, start_date, end_date
    )

    stmt = (
        select(Sale, Customer)
        .join(Customer, Sale.customer_id == Customer.id)
        .where(
            Sale.business_id == business_id,
            Customer.business_id == business_id,
            Sale.sale_status == "completed",
        )
    )
    if resolved_start is not None:
        stmt = stmt.where(Sale.sale_date >= resolved_start)
    if resolved_end is not None:
        stmt = stmt.where(Sale.sale_date <= resolved_end)

    rows = db.execute(stmt).all()

    agg: dict[int, dict[str, object]] = {}
    for sale, customer in rows:
        bucket = agg.setdefault(
            customer.id,
            {
                "customer_id": customer.id,
                "customer_name": customer.customer_name,
                "count": 0,
                "total": Decimal("0.00"),
                "paid": Decimal("0.00"),
                "balance": Decimal("0.00"),
            },
        )
        bucket["count"] = int(bucket["count"]) + 1  # type: ignore[arg-type]
        bucket["total"] = Decimal(bucket["total"]) + Decimal(sale.total_amount)  # type: ignore[arg-type]
        bucket["paid"] = Decimal(bucket["paid"]) + Decimal(sale.amount_paid)  # type: ignore[arg-type]
        bucket["balance"] = Decimal(bucket["balance"]) + Decimal(sale.balance_due)  # type: ignore[arg-type]

    ranked = sorted(
        agg.values(),
        key=lambda b: (Decimal(b["total"]), int(b["count"])),  # type: ignore[arg-type]
        reverse=True,
    )
    total = len(ranked)
    sliced = ranked[skip : skip + limit]

    items = [
        TopCustomerItem(
            customer_id=int(b["customer_id"]),  # type: ignore[arg-type]
            customer_name=str(b["customer_name"]),
            number_of_purchases=int(b["count"]),  # type: ignore[arg-type]
            total_purchase_value=_q2(Decimal(b["total"])),  # type: ignore[arg-type]
            total_amount_paid=_q2(Decimal(b["paid"])),  # type: ignore[arg-type]
            outstanding_balance=_q2(Decimal(b["balance"])),  # type: ignore[arg-type]
        )
        for b in sliced
    ]
    return items, total
