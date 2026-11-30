from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.business_member import BusinessMember
from app.models.user import User
from app.schemas.business import BusinessCreate, BusinessUpdate

OWNER_ROLE = "owner"
AUTHORIZED_UPDATE_ROLES = {"owner", "manager", "admin"}


def create_business(
    db: Session,
    current_user: User,
    payload: BusinessCreate,
) -> Business:
    """Create a business owned by current_user and register owner membership."""
    business = Business(
        business_name=payload.business_name,
        business_type=payload.business_type,
        description=payload.description,
        contact_name=payload.contact_name or current_user.full_name,
        phone=payload.phone,
        email=payload.email,
        address=payload.address,
        city=payload.city,
        state=payload.state,
        pincode=payload.pincode,
        preferred_language=payload.preferred_language,
        currency=payload.currency,
        owner_id=current_user.id,
        is_active=True,
    )
    db.add(business)
    db.flush()

    membership = BusinessMember(
        user_id=current_user.id,
        business_id=business.id,
        role=OWNER_ROLE,
    )
    db.add(membership)
    db.commit()
    db.refresh(business)
    return business


def list_user_businesses(
    db: Session,
    user_id: int,
    include_inactive: bool = False,
) -> list[Business]:
    """Return businesses where the given user is a BusinessMember."""
    stmt = (
        select(Business)
        .join(BusinessMember, BusinessMember.business_id == Business.id)
        .where(BusinessMember.user_id == user_id)
    )
    if not include_inactive:
        stmt = stmt.where(Business.is_active.is_(True))
    stmt = stmt.order_by(Business.created_at.desc(), Business.id.desc())
    return list(db.execute(stmt).scalars().all())


def get_business_with_membership(
    db: Session,
    user_id: int,
    business_id: int,
) -> tuple[Business, BusinessMember] | None:
    """Fetch a business and the user's membership record if they belong to it."""
    stmt = (
        select(Business, BusinessMember)
        .join(BusinessMember, BusinessMember.business_id == Business.id)
        .where(
            Business.id == business_id,
            BusinessMember.user_id == user_id,
        )
    )
    row = db.execute(stmt).first()
    if row is None:
        return None
    return row[0], row[1]


def update_business(
    db: Session,
    business: Business,
    payload: BusinessUpdate,
) -> Business:
    """Update allowed fields on a business without changing owner_id."""
    updates = payload.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        if value is not None or field_name in {
            "description",
            "email",
            "address",
            "city",
            "state",
            "pincode",
        }:
            setattr(business, field_name, value)

    db.add(business)
    db.commit()
    db.refresh(business)
    return business


def deactivate_business(db: Session, business: Business) -> Business:
    """Safely deactivate a business instead of permanently deleting data."""
    business.is_active = False
    db.add(business)
    db.commit()
    db.refresh(business)
    return business
