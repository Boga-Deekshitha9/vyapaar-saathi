from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class InvoiceBusinessInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    business_name: str
    business_type: str
    contact_name: str | None
    phone: str | None
    email: str | None
    address: str | None
    city: str | None
    state: str | None
    pincode: str | None
    currency: str


class InvoiceCustomerInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_name: str
    phone: str | None
    email: str | None
    address: str | None


class InvoiceItem(BaseModel):
    product_id: int
    description: str
    unit: str | None
    quantity: Decimal
    unit_price: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    line_total: Decimal


class InvoiceResponse(BaseModel):
    """Structured JSON invoice representation for a sale."""

    sale_id: int
    invoice_number: str
    invoice_date: datetime
    sale_status: str
    payment_status: str
    business: InvoiceBusinessInfo
    customer: InvoiceCustomerInfo | None
    items: list[InvoiceItem]
    subtotal: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    grand_total: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    notes: str | None
