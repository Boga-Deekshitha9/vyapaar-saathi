"""Extend stock_movements with audit quantities, reason, reference_number, and IN/OUT/ADJUSTMENT types

Revision ID: 0003_extend_stock_movements
Revises: 0002_add_business_profile_fields
Create Date: 2026-11-28 20:32:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0003_extend_stock_movements"
down_revision: Union[str, Sequence[str], None] = "0002_add_business_profile_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add audit columns, composite index, and expand movement_type constraint."""
    op.add_column(
        "stock_movements",
        sa.Column("previous_quantity", sa.Numeric(precision=12, scale=3), nullable=True),
    )
    op.add_column(
        "stock_movements",
        sa.Column("new_quantity", sa.Numeric(precision=12, scale=3), nullable=True),
    )
    op.add_column(
        "stock_movements",
        sa.Column("reason", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "stock_movements",
        sa.Column("reference_number", sa.String(length=100), nullable=True),
    )
    op.create_index(
        "ix_stock_movements_business_product_created",
        "stock_movements",
        ["business_id", "product_id", "created_at"],
        unique=False,
    )
    op.drop_constraint(
        "ck_stock_movements_type", "stock_movements", type_="check"
    )
    op.create_check_constraint(
        "ck_stock_movements_type",
        "stock_movements",
        "movement_type IN ('IN', 'OUT', 'ADJUSTMENT', 'purchase', 'sale', 'adjustment', 'return')",
    )


def downgrade() -> None:
    """Revert stock_movements audit columns, index, and movement_type constraint."""
    op.drop_constraint(
        "ck_stock_movements_type", "stock_movements", type_="check"
    )
    op.create_check_constraint(
        "ck_stock_movements_type",
        "stock_movements",
        "movement_type IN ('purchase', 'sale', 'adjustment', 'return')",
    )
    op.drop_index(
        "ix_stock_movements_business_product_created",
        table_name="stock_movements",
    )
    op.drop_column("stock_movements", "reference_number")
    op.drop_column("stock_movements", "reason")
    op.drop_column("stock_movements", "new_quantity")
    op.drop_column("stock_movements", "previous_quantity")
