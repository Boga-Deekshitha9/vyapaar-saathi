from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_business_member_context
from app.database.connection import get_db
from app.models.business import Business
from app.models.business_member import BusinessMember
from app.schemas.invoice import InvoiceResponse
from app.services.sale_service import get_sale_invoice

router = APIRouter(
    prefix="/businesses/{business_id}/sales",
    tags=["Invoices"],
)


@router.get(
    "/{sale_id}/invoice",
    response_model=InvoiceResponse,
    status_code=status.HTTP_200_OK,
    summary="Get structured JSON invoice for a sale",
    description=(
        "Returns a structured JSON invoice containing business details, "
        "customer details, itemized price/discount/tax snapshots, grand total, "
        "amount paid, and balance due."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired Bearer token"},
        404: {"description": "Business or sale not found"},
    },
)
def read_sale_invoice(
    sale_id: int,
    context: tuple[Business, BusinessMember] = Depends(get_business_member_context),
    db: Session = Depends(get_db),
) -> InvoiceResponse:
    business, _ = context
    return get_sale_invoice(db, business, sale_id)
