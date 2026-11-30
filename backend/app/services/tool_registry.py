from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import re
from typing import Any, Callable

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.business_member import BusinessMember
from app.models.customer import Customer
from app.models.product import Product
from app.models.sale import Sale
from app.models.user import User
from app.schemas.customer import CustomerCreate, CustomerUpdate
from app.schemas.expense import ExpenseCreate, ExpenseUpdate
from app.schemas.payment import SalePaymentCreate
from app.schemas.product import ProductCreate, ProductUpdate
from app.schemas.sale import SaleCancelRequest, SaleCreate, SaleItemCreate
from app.schemas.stock_movement import (
    StockAdjustRequest,
    StockInRequest,
    StockOutRequest,
)
from app.services import (
    business_service,
    customer_service,
    expense_service,
    inventory_service,
    payment_service,
    product_service,
    report_service,
    sale_service,
)


class ClarificationNeededError(Exception):
    """Raised when a product, customer, or sale needs user disambiguation."""

    def __init__(
        self,
        message: str,
        options: list[dict[str, Any]] | None = None,
        field: str = "product_name",
        suggested_quantity: Decimal | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.options = options or []
        self.field = field
        self.suggested_quantity = suggested_quantity


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    input_schema: type[BaseModel]
    requires_confirmation: bool
    requires_editor_role: bool
    handler: Callable[[Session, Business, User, BaseModel], dict[str, Any]]


# ---------------------------------------------------------------------------
# Entity resolution helpers (strictly scoped to business.id)
# ---------------------------------------------------------------------------


def resolve_product_by_name(
    db: Session, business_id: int, product_name: str
) -> Product:
    """Resolve a single active product by name within business_id."""
    query_str = product_name.strip()
    if not query_str:
        raise ClarificationNeededError("Which product would you like to select?")

    stmt = select(Product).where(
        Product.business_id == business_id,
        Product.is_active.is_(True),
    )
    all_products = list(db.execute(stmt).scalars().all())

    q_lower = query_str.lower()
    # Exact match first
    exact = [p for p in all_products if p.product_name.lower() == q_lower]
    if len(exact) == 1:
        return exact[0]

    # Substring or singularized match (e.g. "sarees" -> "saree")
    variants = {q_lower}
    if q_lower.endswith("s") and len(q_lower) > 3:
        variants.add(q_lower[:-1])
    if q_lower.endswith("es") and len(q_lower) > 4:
        variants.add(q_lower[:-2])

    # Multilingual product aliases (Telugu/Hindi to English catalogue names)
    alias_map = {
        "saree": {"చీర", "చీరలు", "సాడీ", "సాడీలు", "साड़ी", "साड़ियाँ", "saari", "sari", "sarees", "cheera", "cheeralu"},
        "rice": {"బియ్యం", "చావల్", "चावल", "biyyam", "chawal"},
        "cotton": {"కాటన్", "कॉटन", "పత్తి", "कपास"},
    }
    for eng_term, terms in alias_map.items():
        if any(term in q_lower for term in terms):
            variants.add(eng_term)

    matches = [
        p
        for p in all_products
        if any(
            v in p.product_name.lower()
            or (p.sku and v in p.sku.lower())
            for v in variants
        )
    ]

    if not matches:
        raise ClarificationNeededError(
            f"I could not find a product matching '{product_name}'. Could you clarify the exact product name?"
        )
    if len(matches) > 1:
        names = [p.product_name for p in matches[:5]]
        raise ClarificationNeededError(
            f"I found multiple products matching '{product_name}': {', '.join(names)}. Which one do you mean?",
            options=[{"id": p.id, "name": p.product_name} for p in matches[:5]],
        )
    return matches[0]


_INVENTORY_TERM_ALIASES = {
    "saree": (
        "sarees", "sari", "saris", "saari", "saaree", "cheera", "cheeralu",
        "చీర", "చీరలు", "చీరలను", "చీరల", "సారీ", "సారీస్",
        "साड़ी", "साड़ियाँ", "साडियां", "साड़ीं",
    ),
    "cotton": (
        "కాటన్", "పత్తి", "పత్తి", "कॉटन", "कपास", "सूती",
    ),
    "silk": ("సిల్క్", "పట్టు", "रेशम", "सिल्क"),
    "designer": ("డిజైనర్", "डिजाइनर", "डिज़ाइनर"),
}

_INVENTORY_MATCH_STOP_WORDS = {
    "i", "we", "you", "the", "a", "an", "my", "our", "sold", "sell", "sale",
    "record", "please", "want", "to", "of", "for", "at", "each", "per",
    "rupee", "rupees", "rs", "inr", "customer", "paid", "pay", "payment",
    "received", "cash", "full", "pending", "amount", "and", "only", "units",
    "unit", "आज", "मैंने", "हमने", "बेची", "बेचा", "बेचीं", "रुपये",
    "ग्राहक", "ने", "दिए", "దయచేసి", "నేను", "మేము", "అమ్మాను", "అమ్మాం",
    "రూపాయలు", "కస్టమర్", "చెల్లించారు",
}


def _normalize_inventory_text(value: str | None) -> str:
    normalized = (value or "").strip().casefold()
    for canonical, aliases in _INVENTORY_TERM_ALIASES.items():
        for alias in sorted(aliases, key=len, reverse=True):
            normalized = re.sub(
                rf"(?<!\w){re.escape(alias.casefold())}(?!\w)",
                canonical,
                normalized,
            )
    tokens = re.findall(r"\w+", normalized, flags=re.UNICODE)
    return " ".join(
        token
        for token in tokens
        if token not in _INVENTORY_MATCH_STOP_WORDS and not token.isdecimal()
    )


def _sale_category_unavailable_message(
    product_name: str,
    category: str,
    available_categories: list[str],
    language: str,
) -> str:
    options = ", ".join(available_categories)
    if language == "hi":
        return (
            f"{category} {product_name} आपके इन्वेंटरी में उपलब्ध नहीं है। "
            f"कृपया उपलब्ध श्रेणी चुनें: {options}।"
        )
    if language == "te":
        return (
            f"{category} {product_name} మీ ఇన్వెంటరీలో లేదు. "
            f"అందుబాటులో ఉన్న వర్గాన్ని ఎంచుకోండి: {options}."
        )
    return (
        f"{category} {product_name.lower()} is not available in your inventory. "
        f"Please select an available {product_name.lower()} category: {options}."
    )


def resolve_sale_product(
    db: Session,
    business_id: int,
    product_name: str,
    product_category: str | None = None,
    product_detail: str | None = None,
    language: str = "en",
) -> Product:
    """Resolve a sale to one active inventory row, never choosing a variant arbitrarily."""
    query = _normalize_inventory_text(product_name)
    if not query:
        raise ClarificationNeededError(
            "Which product would you like to select?", field="product_name"
        )

    products = list(
        db.execute(
            select(Product).where(
                Product.business_id == business_id,
                Product.is_active.is_(True),
            )
        ).scalars().all()
    )
    query_tokens = set(query.split())
    name_matches: list[Product] = []
    for product in products:
        name_tokens = set(_normalize_inventory_text(product.product_name).split())
        if name_tokens and (name_tokens <= query_tokens or query_tokens <= name_tokens):
            name_matches.append(product)

    # Prefer product-name matches over broad substring matches.
    exact_name_matches = [
        product
        for product in name_matches
        if _normalize_inventory_text(product.product_name) == query
    ]
    if exact_name_matches:
        name_matches = exact_name_matches

    if not name_matches:
        raise ClarificationNeededError(
            f"I could not find '{product_name}' in your inventory. "
            "Please choose a product that exists in Inventory.",
            field="product_name",
        )

    requested_category = product_category or ""
    if not requested_category:
        for product in name_matches:
            product_tokens = set(
                _normalize_inventory_text(product.product_name).split()
            )
            extra_tokens = query_tokens - product_tokens
            category_tokens = set(
                _normalize_inventory_text(product.category).split()
            )
            if extra_tokens and category_tokens and category_tokens <= extra_tokens:
                requested_category = " ".join(
                    token for token in query.split() if token in extra_tokens
                )
                break

    if requested_category:
        category_key = _normalize_inventory_text(requested_category)
        category_matches = [
            product
            for product in name_matches
            if _normalize_inventory_text(product.category) == category_key
        ]
        if not category_matches:
            available_categories = sorted(
                {
                    product.category or "Uncategorized"
                    for product in name_matches
                }
            )
            display_category = requested_category.strip()
            display_product = name_matches[0].product_name
            raise ClarificationNeededError(
                _sale_category_unavailable_message(
                    display_product,
                    display_category,
                    available_categories,
                    language,
                ),
                options=[
                    {"category": category}
                    for category in available_categories
                ],
                field="product_category",
            )
        name_matches = category_matches

    if product_detail:
        detail_key = _normalize_inventory_text(product_detail)
        detail_matches = [
            product
            for product in name_matches
            if detail_key
            and (
                _normalize_inventory_text(product.sku) == detail_key
                or detail_key
                in _normalize_inventory_text(
                    f"{product.sku or ''} {product.description or ''}"
                )
            )
        ]
        if not detail_matches:
            raise ClarificationNeededError(
                f"'{product_detail}' does not identify an available "
                f"{name_matches[0].product_name} inventory item. Please provide "
                "a valid SKU or distinguishing detail.",
                field="product_detail",
            )
        name_matches = detail_matches

    if len(name_matches) == 1:
        return name_matches[0]

    product_label = name_matches[0].product_name
    categories = sorted(
        {
            product.category or "Uncategorized"
            for product in name_matches
        }
    )
    has_multiple_categories = len(categories) > 1
    if not requested_category and has_multiple_categories:
        if language == "hi":
            message = (
                f"आपने कौन सा {product_label} बेचा: "
                f"{', '.join(categories)}?"
            )
        elif language == "te":
            message = (
                f"మీరు ఏ రకం {product_label} అమ్మారు: "
                f"{', '.join(categories)}?"
            )
        else:
            message = (
                f"Which type of {product_label.lower()} did you sell: "
                f"{', '.join(categories)}?"
            )
        raise ClarificationNeededError(
            message,
            options=[{"category": category} for category in categories],
            field="product_category",
        )

    detail_options = [
        " / ".join(
            value for value in (product.sku, product.description) if value
        )
        or f"Inventory record {product.id}"
        for product in name_matches[:5]
    ]
    raise ClarificationNeededError(
        f"I found multiple {product_label} items"
        + (
            f" in {requested_category}"
            if requested_category
            else ""
        )
        + f". Please choose a SKU or another distinguishing detail: "
        f"{'; '.join(detail_options)}.",
        options=[
            {
                "id": product.id,
                "sku": product.sku,
                "description": product.description,
            }
            for product in name_matches[:5]
        ],
        field="product_detail",
    )


def resolve_customer_by_name(
    db: Session, business_id: int, customer_name: str
) -> Customer:
    """Resolve a single active customer by name within business_id."""
    q_lower = customer_name.strip().lower()
    if not q_lower:
        raise ClarificationNeededError("Which customer are you referring to?")

    stmt = select(Customer).where(
        Customer.business_id == business_id,
        Customer.is_active.is_(True),
    )
    all_customers = list(db.execute(stmt).scalars().all())

    exact = [c for c in all_customers if c.customer_name.lower() == q_lower]
    if len(exact) == 1:
        return exact[0]

    matches = [c for c in all_customers if q_lower in c.customer_name.lower()]
    if not matches:
        raise ClarificationNeededError(
            f"I could not find a customer named '{customer_name}'. Would you like to add them first or check the name?"
        )
    if len(matches) > 1:
        names = [c.customer_name for c in matches[:5]]
        raise ClarificationNeededError(
            f"I found multiple customers matching '{customer_name}': {', '.join(names)}. Which one?",
            options=[{"id": c.id, "name": c.customer_name} for c in matches[:5]],
        )
    return matches[0]


# ---------------------------------------------------------------------------
# Tool Input Schemas
# ---------------------------------------------------------------------------


class CreateSaleToolInput(BaseModel):
    product_id: int | None = None
    product_name: str | None = None
    product_category: str | None = None
    quantity: Decimal = Field(..., gt=0)
    unit_selling_price: Decimal | None = Field(default=None, ge=0)
    amount_paid: Decimal = Field(default=Decimal("0.00"), ge=0)
    is_full_payment: bool = False
    payment_method: str = "cash"
    customer_id: int | None = None
    customer_name: str | None = None
    notes: str | None = None


class PeriodToolInput(BaseModel):
    period: str | None = "this_month"


class SaleIdToolInput(BaseModel):
    sale_id: int


class CancelSaleToolInput(BaseModel):
    sale_id: int
    reason: str = "Cancelled via voice assistant"


class AddProductToolInput(BaseModel):
    product_name: str = Field(..., min_length=1, max_length=200)
    purchase_price: Decimal = Field(..., ge=0)
    selling_price: Decimal = Field(..., ge=0)
    current_stock: Decimal = Field(default=Decimal("0.000"), ge=0)
    unit: str = "piece"
    category: str | None = None


class ProductQueryToolInput(BaseModel):
    product_id: int | None = None
    product_name: str | None = None


class UpdateProductToolInput(BaseModel):
    product_id: int | None = None
    product_name: str | None = None
    selling_price: Decimal | None = Field(default=None, ge=0)
    purchase_price: Decimal | None = Field(default=None, ge=0)
    low_stock_threshold: Decimal | None = Field(default=None, ge=0)


class StockChangeToolInput(BaseModel):
    product_id: int | None = None
    product_name: str | None = None
    quantity: Decimal = Field(..., gt=0)
    reason: str | None = None


class StockAdjustToolInput(BaseModel):
    product_id: int | None = None
    product_name: str | None = None
    adjusted_quantity: Decimal = Field(..., ge=0)
    reason: str = "Voice stock adjustment"


class CreateExpenseToolInput(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    category: str = Field(default="Other", min_length=1, max_length=100)
    amount: Decimal = Field(..., gt=0)
    payment_method: str = "cash"
    vendor_name: str | None = None
    notes: str | None = None


class ExpenseSearchToolInput(BaseModel):
    search: str | None = None
    category: str | None = None


class ExpenseIdToolInput(BaseModel):
    expense_id: int
    reason: str | None = None


class UpdateExpenseToolInput(BaseModel):
    expense_id: int
    amount: Decimal | None = Field(default=None, gt=0)
    category: str | None = None
    title: str | None = None


class AddCustomerToolInput(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=200)
    phone: str | None = None
    email: str | None = None
    city: str | None = None


class CustomerQueryToolInput(BaseModel):
    customer_id: int | None = None
    customer_name: str | None = None


class UpdateCustomerToolInput(BaseModel):
    customer_id: int
    customer_name: str | None = None
    phone: str | None = None


class RecordPaymentToolInput(BaseModel):
    customer_name: str | None = None
    customer_id: int | None = None
    sale_id: int | None = None
    amount: Decimal = Field(..., gt=0)
    payment_method: str = "cash"
    reference_number: str | None = None


class EmptyToolInput(BaseModel):
    pass


# ---------------------------------------------------------------------------
# Tool Handlers (all delegate to existing milestone services)
# ---------------------------------------------------------------------------


def _handle_create_sale(
    db: Session, business: Business, user: User, data: CreateSaleToolInput
) -> dict[str, Any]:
    product = (
        product_service.get_product_for_business(db, business.id, data.product_id)
        if data.product_id is not None
        else resolve_product_by_name(db, business.id, data.product_name or "")
    )
    if (
        data.product_category is not None
        and _normalize_inventory_text(product.category)
        != _normalize_inventory_text(data.product_category)
    ):
        raise ClarificationNeededError(
            "The selected inventory category has changed. Please select the product category again.",
            field="product_category",
        )
    customer_id = data.customer_id
    if customer_id is None and data.customer_name:
        customer = resolve_customer_by_name(db, business.id, data.customer_name)
        customer_id = customer.id

    unit_selling_price = (
        data.unit_selling_price
        if data.unit_selling_price is not None
        else Decimal(product.selling_price)
    )
    expected_total = (unit_selling_price * data.quantity).quantize(Decimal("0.01"))
    amount_paid = expected_total if data.is_full_payment else data.amount_paid

    sale = sale_service.create_sale(
        db=db,
        business=business,
        current_user=user,
        payload=SaleCreate(
            customer_id=customer_id,
            amount_paid=amount_paid,
            payment_method=data.payment_method,
            notes=data.notes,
            items=[
                SaleItemCreate(
                    product_id=product.id,
                    quantity=data.quantity,
                    unit_selling_price=data.unit_selling_price,
                )
            ],
        ),
        commit=False,
    )
    db.refresh(product)
    return {
        "sale_id": sale.id,
        "invoice_number": sale.invoice_number,
        "product_name": product.product_name,
        "product_category": product.category,
        "unit_selling_price": str(unit_selling_price),
        "quantity": str(data.quantity),
        "total_amount": str(sale.total_amount),
        "amount_paid": str(sale.amount_paid),
        "balance_due": str(sale.balance_due),
        "payment_status": sale.payment_status,
        "remaining_stock": str(product.current_stock),
    }


def _handle_get_recent_sales(
    db: Session, business: Business, user: User, data: EmptyToolInput
) -> dict[str, Any]:
    items, total = sale_service.list_sales(db, business.id, skip=0, limit=5)
    return {
        "total": total,
        "sales": [
            {
                "sale_id": s.id,
                "invoice_number": s.invoice_number,
                "total_amount": str(s.total_amount),
                "payment_status": s.payment_status,
                "sale_status": s.sale_status,
            }
            for s in items
        ],
    }


def _handle_get_sale_details(
    db: Session, business: Business, user: User, data: SaleIdToolInput
) -> dict[str, Any]:
    s = sale_service.get_sale_for_business(db, business.id, data.sale_id)
    return {
        "sale_id": s.id,
        "invoice_number": s.invoice_number,
        "total_amount": str(s.total_amount),
        "amount_paid": str(s.amount_paid),
        "balance_due": str(s.balance_due),
        "payment_status": s.payment_status,
        "sale_status": s.sale_status,
    }


def _handle_get_sales_summary(
    db: Session, business: Business, user: User, data: PeriodToolInput
) -> dict[str, Any]:
    summary = sale_service.get_sales_summary(
        db, business.id, period=data.period or "today"
    )
    return {
        "period": data.period or "today",
        "total_sales": summary.total_sales,
        "total_sales_revenue": str(summary.total_sales_revenue),
        "total_amount_collected": str(summary.total_amount_collected),
        "total_pending_amount": str(summary.total_pending_amount),
        "gross_profit": str(summary.gross_profit),
    }


def _handle_cancel_sale(
    db: Session, business: Business, user: User, data: CancelSaleToolInput
) -> dict[str, Any]:
    sale = sale_service.cancel_sale(
        db, business.id, data.sale_id, SaleCancelRequest(reason=data.reason)
    )
    return {
        "sale_id": sale.id,
        "invoice_number": sale.invoice_number,
        "sale_status": sale.sale_status,
    }


def _handle_add_product(
    db: Session, business: Business, user: User, data: AddProductToolInput
) -> dict[str, Any]:
    prod = product_service.create_product(
        db,
        business,
        ProductCreate(
            product_name=data.product_name,
            purchase_price=data.purchase_price,
            selling_price=data.selling_price,
            current_stock=data.current_stock,
            unit=data.unit,
            category=data.category,
        ),
    )
    return {
        "product_id": prod.id,
        "product_name": prod.product_name,
        "current_stock": str(prod.current_stock),
        "selling_price": str(prod.selling_price),
    }


def _handle_get_stock_quantity(
    db: Session, business: Business, user: User, data: ProductQueryToolInput
) -> dict[str, Any]:
    prod = (
        product_service.get_product_for_business(db, business.id, data.product_id)
        if data.product_id is not None
        else resolve_product_by_name(db, business.id, data.product_name or "")
    )
    is_low = Decimal(prod.current_stock) <= Decimal(prod.low_stock_threshold)
    return {
        "product_id": prod.id,
        "product_name": prod.product_name,
        "current_stock": str(prod.current_stock),
        "unit": prod.unit,
        "low_stock_threshold": str(prod.low_stock_threshold),
        "is_low_stock": is_low,
        "purchase_price": str(prod.purchase_price),
        "selling_price": str(prod.selling_price),
    }


def _handle_search_product(
    db: Session, business: Business, user: User, data: ProductQueryToolInput
) -> dict[str, Any]:
    items, total = product_service.list_products(
        db, business.id, search=data.product_name, is_active=True
    )
    return {
        "total": total,
        "products": [
            {
                "product_id": p.id,
                "product_name": p.product_name,
                "current_stock": str(p.current_stock),
                "unit": p.unit,
                "selling_price": str(p.selling_price),
            }
            for p in items[:10]
        ],
    }


def _handle_update_product(
    db: Session, business: Business, user: User, data: UpdateProductToolInput
) -> dict[str, Any]:
    prod = (
        product_service.get_product_for_business(db, business.id, data.product_id)
        if data.product_id is not None
        else resolve_product_by_name(db, business.id, data.product_name or "")
    )
    updated = product_service.update_product(
        db,
        prod,
        ProductUpdate(
            selling_price=data.selling_price,
            purchase_price=data.purchase_price,
            low_stock_threshold=data.low_stock_threshold,
        ),
    )
    return {
        "product_id": updated.id,
        "product_name": updated.product_name,
        "selling_price": str(updated.selling_price),
        "purchase_price": str(updated.purchase_price),
    }


def _handle_add_stock(
    db: Session, business: Business, user: User, data: StockChangeToolInput
) -> dict[str, Any]:
    prod = (
        product_service.get_product_for_business(db, business.id, data.product_id)
        if data.product_id is not None
        else resolve_product_by_name(db, business.id, data.product_name or "")
    )
    updated_prod, movement = inventory_service.add_stock(
        db,
        business.id,
        prod.id,
        StockInRequest(
            quantity=data.quantity,
            reason=data.reason or "Added via voice assistant",
        ),
    )
    return {
        "product_id": updated_prod.id,
        "product_name": updated_prod.product_name,
        "quantity_added": str(data.quantity),
        "new_stock": str(updated_prod.current_stock),
        "unit": updated_prod.unit,
        "movement_id": movement.id,
    }


def _handle_remove_stock(
    db: Session, business: Business, user: User, data: StockChangeToolInput
) -> dict[str, Any]:
    prod = (
        product_service.get_product_for_business(db, business.id, data.product_id)
        if data.product_id is not None
        else resolve_product_by_name(db, business.id, data.product_name or "")
    )
    updated_prod, movement = inventory_service.remove_stock(
        db,
        business.id,
        prod.id,
        StockOutRequest(
            quantity=data.quantity,
            reason=data.reason or "Removed via voice assistant",
        ),
    )
    return {
        "product_id": updated_prod.id,
        "product_name": updated_prod.product_name,
        "quantity_removed": str(data.quantity),
        "new_stock": str(updated_prod.current_stock),
        "movement_id": movement.id,
    }


def _handle_adjust_stock(
    db: Session, business: Business, user: User, data: StockAdjustToolInput
) -> dict[str, Any]:
    prod = (
        product_service.get_product_for_business(db, business.id, data.product_id)
        if data.product_id is not None
        else resolve_product_by_name(db, business.id, data.product_name or "")
    )
    updated_prod, movement = inventory_service.adjust_stock(
        db,
        business.id,
        prod.id,
        StockAdjustRequest(
            adjusted_quantity=data.adjusted_quantity, reason=data.reason
        ),
    )
    return {
        "product_id": updated_prod.id,
        "product_name": updated_prod.product_name,
        "new_stock": str(updated_prod.current_stock),
        "movement_id": movement.id,
    }


def _handle_low_stock(
    db: Session, business: Business, user: User, data: EmptyToolInput
) -> dict[str, Any]:
    items = inventory_service.get_low_stock_products(db, business.id)
    return {
        "count": len(items),
        "items": [
            {
                "product_name": item.product_name,
                "available_quantity": str(item.available_quantity),
                "unit": item.unit,
                "is_out_of_stock": item.is_out_of_stock,
            }
            for item in items
        ],
    }


def _handle_out_of_stock(
    db: Session, business: Business, user: User, data: EmptyToolInput
) -> dict[str, Any]:
    items = inventory_service.get_low_stock_products(
        db, business.id, out_of_stock_only=True
    )
    return {
        "count": len(items),
        "items": [{"product_name": item.product_name} for item in items],
    }


def _handle_inventory_summary(
    db: Session, business: Business, user: User, data: EmptyToolInput
) -> dict[str, Any]:
    summary = inventory_service.get_inventory_summary(db, business.id)
    return {
        "total_active_products": summary.total_active_products,
        "zero_stock_products": summary.zero_stock_products,
        "low_stock_products": summary.low_stock_products,
        "total_inventory_purchase_value": str(summary.total_inventory_purchase_value),
    }


def _handle_create_expense(
    db: Session, business: Business, user: User, data: CreateExpenseToolInput
) -> dict[str, Any]:
    expense = expense_service.create_expense(
        db,
        business.id,
        user,
        ExpenseCreate(
            title=data.title,
            category=data.category,
            amount=data.amount,
            payment_method=data.payment_method,
            vendor_name=data.vendor_name,
            notes=data.notes,
        ),
    )
    return {
        "expense_id": expense.id,
        "title": expense.title,
        "category": expense.category,
        "amount": str(expense.amount),
    }


def _handle_search_expenses(
    db: Session, business: Business, user: User, data: ExpenseSearchToolInput
) -> dict[str, Any]:
    items, total = expense_service.list_expenses(
        db,
        business.id,
        search=data.search,
        category=data.category,
        status_filter="active",
        limit=5,
    )
    return {
        "total": total,
        "expenses": [
            {
                "expense_id": e.id,
                "title": e.title,
                "category": e.category,
                "amount": str(e.amount),
            }
            for e in items
        ],
    }


def _handle_update_expense(
    db: Session, business: Business, user: User, data: UpdateExpenseToolInput
) -> dict[str, Any]:
    exp = expense_service.update_expense(
        db,
        business.id,
        data.expense_id,
        user,
        ExpenseUpdate(amount=data.amount, category=data.category, title=data.title),
    )
    return {"expense_id": exp.id, "amount": str(exp.amount), "category": exp.category}


def _handle_cancel_expense(
    db: Session, business: Business, user: User, data: ExpenseIdToolInput
) -> dict[str, Any]:
    exp = expense_service.cancel_expense(
        db, business.id, data.expense_id, user, data.reason
    )
    return {"expense_id": exp.id, "status": exp.status}


def _handle_expense_summary(
    db: Session, business: Business, user: User, data: PeriodToolInput
) -> dict[str, Any]:
    summary = expense_service.get_expense_summary(
        db, business.id, period=data.period or "this_month"
    )
    return {
        "total_expense_amount": str(summary.total_expense_amount),
        "total_expenses_count": summary.total_expenses_count,
    }


def _handle_add_customer(
    db: Session, business: Business, user: User, data: AddCustomerToolInput
) -> dict[str, Any]:
    cust = customer_service.create_customer(
        db,
        business.id,
        CustomerCreate(
            customer_name=data.customer_name,
            phone=data.phone,
            email=data.email,
            city=data.city,
        ),
    )
    return {"customer_id": cust.id, "customer_name": cust.customer_name}


def _handle_search_customer(
    db: Session, business: Business, user: User, data: CustomerQueryToolInput
) -> dict[str, Any]:
    items, total = customer_service.list_customers(
        db, business.id, search=data.customer_name, limit=10
    )
    return {
        "total": total,
        "customers": [
            {
                "customer_id": c.id,
                "customer_name": c.customer_name,
                "outstanding_balance": str(c.total_outstanding_balance),
            }
            for c in items
        ],
    }


def _handle_update_customer(
    db: Session, business: Business, user: User, data: UpdateCustomerToolInput
) -> dict[str, Any]:
    cust = customer_service.update_customer(
        db,
        business.id,
        data.customer_id,
        CustomerUpdate(customer_name=data.customer_name, phone=data.phone),
    )
    return {"customer_id": cust.id, "customer_name": cust.customer_name}


def _handle_deactivate_customer(
    db: Session, business: Business, user: User, data: CustomerQueryToolInput
) -> dict[str, Any]:
    cust = (
        customer_service.get_customer_for_business(db, business.id, data.customer_id)
        if data.customer_id is not None
        else resolve_customer_by_name(db, business.id, data.customer_name or "")
    )
    deact = customer_service.deactivate_customer(db, business.id, cust.id)
    return {"customer_id": deact.id, "is_active": deact.is_active}


def _handle_customer_history(
    db: Session, business: Business, user: User, data: CustomerQueryToolInput
) -> dict[str, Any]:
    cust = (
        customer_service.get_customer_for_business(db, business.id, data.customer_id)
        if data.customer_id is not None
        else resolve_customer_by_name(db, business.id, data.customer_name or "")
    )
    items, total = customer_service.get_customer_purchase_history(
        db, business.id, cust.id, limit=5
    )
    return {
        "customer_name": cust.customer_name,
        "total": total,
        "invoices": [
            {
                "invoice_number": i.invoice_number,
                "sale_total": str(i.sale_total),
                "balance_due": str(i.balance_due),
            }
            for i in items
        ],
    }


def _handle_outstanding_balances(
    db: Session, business: Business, user: User, data: CustomerQueryToolInput
) -> dict[str, Any]:
    if data.customer_id is not None or data.customer_name:
        cust = (
            customer_service.get_customer_for_business(db, business.id, data.customer_id)
            if data.customer_id is not None
            else resolve_customer_by_name(db, business.id, data.customer_name or "")
        )
        bal = customer_service.get_customer_balance(db, business.id, cust.id)
        return {
            "customer_name": cust.customer_name,
            "total_outstanding_balance": str(bal.total_outstanding_balance),
        }

    items, _ = customer_service.list_customers(db, business.id, is_active=True, limit=100)
    with_due = [
        {
            "customer_name": c.customer_name,
            "outstanding_balance": str(c.total_outstanding_balance),
        }
        for c in items
        if c.total_outstanding_balance > Decimal("0.00")
    ]
    total_due = sum(
        (c.total_outstanding_balance for c in items), Decimal("0.00")
    )
    return {
        "customers_with_pending": with_due,
        "total_outstanding": str(total_due),
    }


def resolve_sale_for_customer_payment(
    db: Session,
    business_id: int,
    data: RecordPaymentToolInput,
) -> tuple[Customer, Sale]:
    """Resolve the customer and single pending sale for payment, or ask clarification."""
    cust = (
        customer_service.get_customer_for_business(db, business_id, data.customer_id)
        if data.customer_id is not None
        else resolve_customer_by_name(db, business_id, data.customer_name or "")
    )
    if data.sale_id is not None:
        sale = sale_service.get_sale_for_business(db, business_id, data.sale_id)
        if sale.customer_id != cust.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Sale does not belong to the specified customer",
            )
        return cust, sale

    pending_sales = list(
        db.execute(
            select(Sale)
            .where(
                Sale.business_id == business_id,
                Sale.customer_id == cust.id,
                Sale.sale_status == "completed",
                Sale.balance_due > Decimal("0.00"),
            )
            .order_by(Sale.sale_date.asc())
        )
        .scalars()
        .all()
    )
    if not pending_sales:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{cust.customer_name} has no pending unpaid invoices",
        )
    if len(pending_sales) > 1:
        options_str = ", ".join(
            f"{s.invoice_number} (₹{s.balance_due} due)" for s in pending_sales[:5]
        )
        raise ClarificationNeededError(
            f"{cust.customer_name} has multiple pending invoices: {options_str}. Which invoice is this payment for?",
            options=[
                {
                    "sale_id": s.id,
                    "invoice_number": s.invoice_number,
                    "balance_due": str(s.balance_due),
                }
                for s in pending_sales[:5]
            ],
        )
    return cust, pending_sales[0]


def _handle_record_payment(
    db: Session, business: Business, user: User, data: RecordPaymentToolInput
) -> dict[str, Any]:
    cust, sale = resolve_sale_for_customer_payment(db, business.id, data)
    payment = payment_service.record_sale_payment(
        db,
        business.id,
        sale.id,
        SalePaymentCreate(
            amount=data.amount,
            payment_method=data.payment_method,
            reference_number=data.reference_number,
        ),
    )
    db.refresh(sale)
    return {
        "payment_id": payment.id,
        "customer_name": cust.customer_name,
        "invoice_number": sale.invoice_number,
        "amount_paid_now": str(payment.amount),
        "remaining_balance": str(sale.balance_due),
        "payment_status": sale.payment_status,
    }


def _handle_profit_or_financial(
    db: Session, business: Business, user: User, data: PeriodToolInput
) -> dict[str, Any]:
    fin = report_service.get_financial_report(
        db, business.id, period=data.period or "this_month"
    )
    return {
        "period": data.period or "this_month",
        "net_sales": str(fin.net_sales),
        "cost_of_goods_sold": str(fin.cost_of_goods_sold),
        "gross_profit": str(fin.gross_profit),
        "operating_expenses": str(fin.operating_expenses),
        "estimated_operating_profit": str(fin.estimated_operating_profit),
        "total_payments_collected": str(fin.total_payments_collected),
        "outstanding_customer_balances": str(fin.outstanding_customer_balances),
    }


def _handle_dashboard(
    db: Session, business: Business, user: User, data: PeriodToolInput
) -> dict[str, Any]:
    d = report_service.get_dashboard_overview(
        db, business.id, period=data.period or "this_month"
    )
    return {
        "total_sales_revenue": str(d.sales.total_sales_revenue),
        "completed_orders_count": d.sales.completed_orders_count,
        "total_expenses": str(d.expenses.total_expenses),
        "estimated_operating_profit": str(d.profit.estimated_operating_profit),
        "total_amount_collected": str(d.payments.total_amount_collected),
        "outstanding_balances": str(d.payments.total_outstanding_customer_balances),
    }


def _handle_daily_report(
    db: Session, business: Business, user: User, data: EmptyToolInput
) -> dict[str, Any]:
    r = report_service.get_daily_report(db, business.id)
    return {
        "date": str(r.report_date),
        "sales_count": r.sales_count,
        "sales_revenue": str(r.sales_revenue),
        "expenses": str(r.expenses),
        "estimated_operating_profit": str(r.estimated_operating_profit),
    }


def _handle_monthly_report(
    db: Session, business: Business, user: User, data: EmptyToolInput
) -> dict[str, Any]:
    r = report_service.get_monthly_report(db, business.id)
    return {
        "year": r.year,
        "month": r.month,
        "total_sales": str(r.total_sales),
        "total_expenses": str(r.total_expenses),
        "estimated_operating_profit": str(r.estimated_operating_profit),
    }


def _handle_sales_report(
    db: Session, business: Business, user: User, data: PeriodToolInput
) -> dict[str, Any]:
    r = report_service.get_sales_analytics(
        db, business.id, period=data.period or "this_month"
    )
    return {
        "total_sales": str(r.total_sales),
        "total_completed_orders": r.total_completed_orders,
        "top_selling_products": [
            {"product_name": p.product_name, "quantity_sold": str(p.quantity_sold), "revenue": str(p.revenue)}
            for p in r.top_selling_products[:5]
        ],
    }


def _handle_expense_report(
    db: Session, business: Business, user: User, data: PeriodToolInput
) -> dict[str, Any]:
    r = report_service.get_expense_analytics(
        db, business.id, period=data.period or "this_month"
    )
    return {
        "total_expenses": str(r.total_expenses),
        "highest_categories": [
            {"category": c.category, "total_amount": str(c.total_amount)}
            for c in r.highest_expense_categories[:3]
        ],
    }


def _handle_inventory_report(
    db: Session, business: Business, user: User, data: EmptyToolInput
) -> dict[str, Any]:
    r = report_service.get_inventory_analytics(db, business.id)
    return {
        "total_active_products": r.total_active_products,
        "inventory_purchase_value": str(r.inventory_purchase_value),
        "low_stock_count": len(r.low_stock_products),
    }


def _handle_customer_report(
    db: Session, business: Business, user: User, data: PeriodToolInput
) -> dict[str, Any]:
    r = report_service.get_customer_analytics(
        db, business.id, period=data.period or "this_month"
    )
    return {
        "total_active_customers": r.total_active_customers,
        "repeat_customers": r.repeat_customers,
        "customers_with_outstanding_balances": r.customers_with_outstanding_balances,
    }


def _handle_business_info(
    db: Session, business: Business, user: User, data: EmptyToolInput
) -> dict[str, Any]:
    inv = inventory_service.get_inventory_summary(db, business.id)
    return {
        "business_id": business.id,
        "business_name": business.business_name,
        "business_type": business.business_type,
        "preferred_language": business.preferred_language,
        "total_active_products": inv.total_active_products,
        "total_inventory_purchase_value": str(inv.total_inventory_purchase_value),
    }


# ---------------------------------------------------------------------------
# Controlled Registry
# ---------------------------------------------------------------------------

TOOL_REGISTRY: dict[str, ToolDefinition] = {
    "create_sale": ToolDefinition(
        name="create_sale",
        description="Record a new sale and deduct inventory",
        input_schema=CreateSaleToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_create_sale,
    ),
    "get_recent_sales": ToolDefinition(
        name="get_recent_sales",
        description="List recent sales for the business",
        input_schema=EmptyToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_get_recent_sales,
    ),
    "get_sale_details": ToolDefinition(
        name="get_sale_details",
        description="Get details for a specific sale ID",
        input_schema=SaleIdToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_get_sale_details,
    ),
    "get_sales_summary": ToolDefinition(
        name="get_sales_summary",
        description="Get sales summary for today, this_week, or this_month",
        input_schema=PeriodToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_get_sales_summary,
    ),
    "cancel_sale": ToolDefinition(
        name="cancel_sale",
        description="Cancel a completed sale and restore inventory",
        input_schema=CancelSaleToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_cancel_sale,
    ),
    "add_product": ToolDefinition(
        name="add_product",
        description="Add a new product to the business catalog",
        input_schema=AddProductToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_add_product,
    ),
    "search_product": ToolDefinition(
        name="search_product",
        description="Search products by name or SKU",
        input_schema=ProductQueryToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_search_product,
    ),
    "get_stock_quantity": ToolDefinition(
        name="get_stock_quantity",
        description="Check current stock quantity and price for a product",
        input_schema=ProductQueryToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_get_stock_quantity,
    ),
    "update_product": ToolDefinition(
        name="update_product",
        description="Update product prices or low-stock threshold",
        input_schema=UpdateProductToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_update_product,
    ),
    "add_stock": ToolDefinition(
        name="add_stock",
        description="Add stock to an existing product",
        input_schema=StockChangeToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_add_stock,
    ),
    "remove_stock": ToolDefinition(
        name="remove_stock",
        description="Remove stock from an existing product",
        input_schema=StockChangeToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_remove_stock,
    ),
    "adjust_stock": ToolDefinition(
        name="adjust_stock",
        description="Adjust product stock to an exact quantity",
        input_schema=StockAdjustToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_adjust_stock,
    ),
    "get_low_stock_products": ToolDefinition(
        name="get_low_stock_products",
        description="List products at or below low-stock threshold",
        input_schema=EmptyToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_low_stock,
    ),
    "get_out_of_stock_products": ToolDefinition(
        name="get_out_of_stock_products",
        description="List products with zero stock",
        input_schema=EmptyToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_out_of_stock,
    ),
    "get_inventory_summary": ToolDefinition(
        name="get_inventory_summary",
        description="Get aggregate inventory summary",
        input_schema=EmptyToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_inventory_summary,
    ),
    "create_expense": ToolDefinition(
        name="create_expense",
        description="Record a business expense",
        input_schema=CreateExpenseToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_create_expense,
    ),
    "search_expenses": ToolDefinition(
        name="search_expenses",
        description="Search business expenses",
        input_schema=ExpenseSearchToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_search_expenses,
    ),
    "update_expense": ToolDefinition(
        name="update_expense",
        description="Update an existing expense",
        input_schema=UpdateExpenseToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_update_expense,
    ),
    "cancel_expense": ToolDefinition(
        name="cancel_expense",
        description="Cancel an existing expense",
        input_schema=ExpenseIdToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_cancel_expense,
    ),
    "get_expense_summary": ToolDefinition(
        name="get_expense_summary",
        description="Get expense summary for a period",
        input_schema=PeriodToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_expense_summary,
    ),
    "add_customer": ToolDefinition(
        name="add_customer",
        description="Add a new customer",
        input_schema=AddCustomerToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_add_customer,
    ),
    "search_customer": ToolDefinition(
        name="search_customer",
        description="Search customers by name, phone, or email",
        input_schema=CustomerQueryToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_search_customer,
    ),
    "update_customer": ToolDefinition(
        name="update_customer",
        description="Update customer details",
        input_schema=UpdateCustomerToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_update_customer,
    ),
    "deactivate_customer": ToolDefinition(
        name="deactivate_customer",
        description="Deactivate a customer",
        input_schema=CustomerQueryToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_deactivate_customer,
    ),
    "get_customer_purchase_history": ToolDefinition(
        name="get_customer_purchase_history",
        description="Get a customer's purchase history",
        input_schema=CustomerQueryToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_customer_history,
    ),
    "get_outstanding_customer_balances": ToolDefinition(
        name="get_outstanding_customer_balances",
        description="Get pending customer balances",
        input_schema=CustomerQueryToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_outstanding_balances,
    ),
    "record_payment": ToolDefinition(
        name="record_payment",
        description="Record a payment against a customer's pending sale",
        input_schema=RecordPaymentToolInput,
        requires_confirmation=True,
        requires_editor_role=True,
        handler=_handle_record_payment,
    ),
    "get_dashboard": ToolDefinition(
        name="get_dashboard",
        description="Get business dashboard overview",
        input_schema=PeriodToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_dashboard,
    ),
    "get_daily_report": ToolDefinition(
        name="get_daily_report",
        description="Get today's business report",
        input_schema=EmptyToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_daily_report,
    ),
    "get_monthly_report": ToolDefinition(
        name="get_monthly_report",
        description="Get monthly business report",
        input_schema=EmptyToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_monthly_report,
    ),
    "get_financial_report": ToolDefinition(
        name="get_financial_report",
        description="Get financial P&L report",
        input_schema=PeriodToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_profit_or_financial,
    ),
    "get_profit_summary": ToolDefinition(
        name="get_profit_summary",
        description="Get gross and operating profit summary",
        input_schema=PeriodToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_profit_or_financial,
    ),
    "get_sales_report": ToolDefinition(
        name="get_sales_report",
        description="Get sales analytics and top-selling products",
        input_schema=PeriodToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_sales_report,
    ),
    "get_expense_report": ToolDefinition(
        name="get_expense_report",
        description="Get expense analytics by category",
        input_schema=PeriodToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_expense_report,
    ),
    "get_inventory_report": ToolDefinition(
        name="get_inventory_report",
        description="Get inventory analytics",
        input_schema=EmptyToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_inventory_report,
    ),
    "get_customer_report": ToolDefinition(
        name="get_customer_report",
        description="Get customer analytics",
        input_schema=PeriodToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_customer_report,
    ),
    "get_business_info": ToolDefinition(
        name="get_business_info",
        description="Get business details, product count, and stock value",
        input_schema=EmptyToolInput,
        requires_confirmation=False,
        requires_editor_role=False,
        handler=_handle_business_info,
    ),
}


def list_tool_descriptions() -> list[dict[str, str]]:
    """Return lightweight tool catalog for LLM context."""
    return [
        {"name": t.name, "description": t.description}
        for t in TOOL_REGISTRY.values()
    ]


def execute_registered_tool(
    db: Session,
    business: Business,
    membership: BusinessMember,
    user: User,
    tool_name: str,
    raw_arguments: dict[str, Any],
) -> dict[str, Any]:
    """Validate permissions and input schema, then execute a registered tool."""
    tool = TOOL_REGISTRY.get(tool_name)
    if tool is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported assistant tool: '{tool_name}'",
        )
    if tool.requires_editor_role and (
        membership.role not in business_service.AUTHORIZED_UPDATE_ROLES
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to perform this business action",
        )
    validated = tool.input_schema.model_validate(raw_arguments)
    return tool.handler(db, business, user, validated)
