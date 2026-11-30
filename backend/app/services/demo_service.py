from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.business import Business
from app.models.business_member import BusinessMember
from app.models.customer import Customer
from app.models.expense import Expense
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.models.user import User
from app.schemas.auth import TokenResponse
from app.schemas.sale import SaleCreate, SaleItemCreate
from app.schemas.user import UserResponse
from app.services.sale_service import create_sale


def create_demo_session(db: Session) -> TokenResponse:
    """Create an isolated demo identity, business, sample ledger, and access token."""
    user = User(
        full_name="Demo Shopkeeper",
        email=f"demo-{uuid.uuid4().hex}@demo.invalid",
        password_hash=hash_password(secrets.token_urlsafe(32)),
        is_active=True,
    )
    db.add(user)
    db.flush()

    business = Business(
        business_name="Lakshmi Saree Collections (Demo)",
        business_type="Saree shop",
        description="Fictional retail business for the Vyapaar Saathi demo",
        contact_name="Lakshmi",
        phone="+91 90000 10000",
        address="12 Main Bazaar Road",
        city="Vijayawada",
        state="Andhra Pradesh",
        pincode="520001",
        preferred_language="en",
        currency="INR",
        owner_id=user.id,
        is_active=True,
    )
    db.add(business)
    db.flush()
    db.add(BusinessMember(user_id=user.id, business_id=business.id, role="owner"))

    customers = {
        "sunitha": Customer(
            business_id=business.id,
            customer_name="Sunitha Rao",
            phone="+91 90000 10001",
            address="Governorpet",
            city="Vijayawada",
            state="Andhra Pradesh",
        ),
        "ramesh": Customer(
            business_id=business.id,
            customer_name="Ramesh Babu",
            phone="+91 90000 10002",
            address="Benz Circle",
            city="Vijayawada",
            state="Andhra Pradesh",
        ),
        "meera": Customer(
            business_id=business.id,
            customer_name="Meera Devi",
            phone="+91 90000 10003",
            address="Patamata",
            city="Vijayawada",
            state="Andhra Pradesh",
        ),
    }
    db.add_all(customers.values())
    db.flush()

    initial_stock = {
        "cotton": Decimal("12"),
        "silk": Decimal("6"),
        "blouse": Decimal("4"),
        "banarasi": Decimal("9"),
    }
    products = {
        "cotton": Product(
            business_id=business.id,
            product_name="Mangalgiri Cotton Saree",
            category="Cotton Sarees",
            sku="DEMO-COT-001",
            purchase_price=Decimal("1150.00"),
            selling_price=Decimal("1850.00"),
            current_stock=initial_stock["cotton"],
            low_stock_threshold=Decimal("5"),
            unit="pcs",
        ),
        "silk": Product(
            business_id=business.id,
            product_name="Kanchipuram Pure Silk Saree",
            category="Silk Sarees",
            sku="DEMO-SILK-001",
            purchase_price=Decimal("3200.00"),
            selling_price=Decimal("5250.00"),
            current_stock=initial_stock["silk"],
            low_stock_threshold=Decimal("3"),
            unit="pcs",
        ),
        "blouse": Product(
            business_id=business.id,
            product_name="Embroidered Maggam Blouse Piece",
            category="Blouses & Accessories",
            sku="DEMO-BLS-001",
            purchase_price=Decimal("380.00"),
            selling_price=Decimal("650.00"),
            current_stock=initial_stock["blouse"],
            low_stock_threshold=Decimal("5"),
            unit="pcs",
        ),
        "banarasi": Product(
            business_id=business.id,
            product_name="Banarasi Georgette Festive Saree",
            category="Festive Wear",
            sku="DEMO-BAN-001",
            purchase_price=Decimal("2100.00"),
            selling_price=Decimal("3400.00"),
            current_stock=initial_stock["banarasi"],
            low_stock_threshold=Decimal("4"),
            unit="pcs",
        ),
    }
    db.add_all(products.values())
    db.flush()

    for key, product in products.items():
        db.add(
            StockMovement(
                business_id=business.id,
                product_id=product.id,
                movement_type="IN",
                quantity=initial_stock[key],
                previous_quantity=Decimal("0"),
                new_quantity=initial_stock[key],
                reason="Initial demo stock",
                reference_type="demo_seed",
            )
        )

    now = datetime.now(timezone.utc).replace(hour=10, minute=15, second=0, microsecond=0)
    sales = (
        (
            "cotton",
            "sunitha",
            1,
            Decimal("1850.00"),
            now,
            "Demo opening sale",
        ),
        (
            "silk",
            "ramesh",
            1,
            Decimal("2000.00"),
            now - timedelta(hours=1),
            "Part payment received by UPI",
        ),
        (
            "banarasi",
            "meera",
            1,
            Decimal("0.00"),
            now - timedelta(days=3),
            "Balance due from customer",
        ),
        (
            "cotton",
            "sunitha",
            2,
            Decimal("0.00"),
            now - timedelta(days=5),
            "Credit sale",
        ),
    )
    for product_key, customer_key, quantity, amount_paid, sale_date, notes in sales:
        product = products[product_key]
        create_sale(
            db,
            business,
            user,
            SaleCreate(
                customer_id=customers[customer_key].id,
                amount_paid=amount_paid,
                payment_method="cash",
                sale_date=sale_date,
                notes=notes,
                items=[
                    SaleItemCreate(
                        product_id=product.id,
                        quantity=Decimal(quantity),
                        unit_selling_price=product.selling_price,
                    )
                ],
            ),
            commit=False,
        )

    for days_ago, title, category, amount, method in (
        (0, "Courier and local delivery", "Transport", "450.00", "Cash"),
        (0, "Gift wrapping and carry bags", "Packaging", "320.00", "UPI"),
        (2, "Monthly shop rent", "Rent", "12000.00", "Bank Transfer"),
        (4, "Electricity bill", "Electricity", "1850.00", "UPI"),
        (6, "Display and lighting repair", "Other", "950.00", "Cash"),
    ):
        expense_date = (now - timedelta(days=days_ago)).replace(hour=12)
        db.add(
            Expense(
                business_id=business.id,
                created_by_user_id=user.id,
                title=title,
                description=title,
                category=category,
                amount=Decimal(amount),
                expense_date=expense_date,
                payment_method=method,
                status="active",
                is_active=True,
            )
        )

    db.commit()
    db.refresh(user)
    access_token, expires_in = create_access_token(subject=user.id)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
        user_id=user.id,
        user=UserResponse.model_validate(user),
    )
