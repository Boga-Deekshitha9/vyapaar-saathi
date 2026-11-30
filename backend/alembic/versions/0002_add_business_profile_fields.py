"""Add business profile fields and status to businesses table

Revision ID: 0002_add_business_profile_fields
Revises: 0001_initial_schema
Create Date: 2026-11-28 20:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0002_add_business_profile_fields"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add profile, contact, address, currency, and status columns to businesses."""
    op.add_column("businesses", sa.Column("description", sa.Text(), nullable=True))
    op.add_column(
        "businesses", sa.Column("contact_name", sa.String(length=150), nullable=True)
    )
    op.add_column(
        "businesses", sa.Column("phone", sa.String(length=30), nullable=True)
    )
    op.add_column(
        "businesses", sa.Column("email", sa.String(length=255), nullable=True)
    )
    op.add_column(
        "businesses", sa.Column("address", sa.String(length=500), nullable=True)
    )
    op.add_column(
        "businesses", sa.Column("city", sa.String(length=100), nullable=True)
    )
    op.add_column(
        "businesses", sa.Column("state", sa.String(length=100), nullable=True)
    )
    op.add_column(
        "businesses", sa.Column("pincode", sa.String(length=20), nullable=True)
    )
    op.add_column(
        "businesses",
        sa.Column(
            "currency",
            sa.String(length=10),
            server_default=sa.text("'INR'"),
            nullable=False,
        ),
    )
    op.add_column(
        "businesses",
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
    )
    op.create_index(
        op.f("ix_businesses_is_active"), "businesses", ["is_active"], unique=False
    )
    op.alter_column(
        "businesses",
        "preferred_language",
        existing_type=sa.String(length=10),
        server_default=sa.text("'en'"),
        existing_nullable=False,
    )


def downgrade() -> None:
    """Revert business profile columns and preferred_language default."""
    op.alter_column(
        "businesses",
        "preferred_language",
        existing_type=sa.String(length=10),
        server_default=sa.text("'te'"),
        existing_nullable=False,
    )
    op.drop_index(op.f("ix_businesses_is_active"), table_name="businesses")
    op.drop_column("businesses", "is_active")
    op.drop_column("businesses", "currency")
    op.drop_column("businesses", "pincode")
    op.drop_column("businesses", "state")
    op.drop_column("businesses", "city")
    op.drop_column("businesses", "address")
    op.drop_column("businesses", "email")
    op.drop_column("businesses", "phone")
    op.drop_column("businesses", "contact_name")
    op.drop_column("businesses", "description")
