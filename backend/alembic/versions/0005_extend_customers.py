"""Extend customers table with location, notes, is_active, updated_at, and indexes

Revision ID: 0005_extend_customers
Revises: 0004_extend_sales_and_items
Create Date: 2026-11-28 21:16:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0005_extend_customers"
down_revision: Union[str, Sequence[str], None] = "0004_extend_sales_and_items"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add city, state, pincode, notes, is_active, updated_at, and indexes to customers."""
    op.add_column(
        "customers", sa.Column("city", sa.String(length=100), nullable=True)
    )
    op.add_column(
        "customers", sa.Column("state", sa.String(length=100), nullable=True)
    )
    op.add_column(
        "customers", sa.Column("pincode", sa.String(length=20), nullable=True)
    )
    op.add_column("customers", sa.Column("notes", sa.Text(), nullable=True))
    op.add_column(
        "customers",
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
    )
    op.add_column(
        "customers",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_customers_business_active",
        "customers",
        ["business_id", "is_active"],
        unique=False,
    )
    op.create_index(
        "ix_customers_business_phone",
        "customers",
        ["business_id", "phone"],
        unique=False,
    )


def downgrade() -> None:
    """Revert customer profile, status, and index additions."""
    op.drop_index("ix_customers_business_phone", table_name="customers")
    op.drop_index("ix_customers_business_active", table_name="customers")
    op.drop_column("customers", "updated_at")
    op.drop_column("customers", "is_active")
    op.drop_column("customers", "notes")
    op.drop_column("customers", "pincode")
    op.drop_column("customers", "state")
    op.drop_column("customers", "city")
