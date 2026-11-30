"""Extend expenses table with title, vendor, audit fields, status, and reporting indexes

Revision ID: 0006_extend_expenses
Revises: 0005_extend_customers
Create Date: 2026-11-28 21:22:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0006_extend_expenses"
down_revision: Union[str, Sequence[str], None] = "0005_extend_customers"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add expense metadata, audit, soft-cancellation columns, and reporting indexes."""
    op.add_column(
        "expenses", sa.Column("title", sa.String(length=200), nullable=True)
    )
    op.add_column(
        "expenses", sa.Column("vendor_name", sa.String(length=200), nullable=True)
    )
    op.add_column(
        "expenses", sa.Column("reference_number", sa.String(length=120), nullable=True)
    )
    op.add_column(
        "expenses", sa.Column("receipt_url", sa.String(length=500), nullable=True)
    )
    op.add_column("expenses", sa.Column("notes", sa.Text(), nullable=True))
    op.add_column(
        "expenses",
        sa.Column(
            "status",
            sa.String(length=30),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
    )
    op.add_column(
        "expenses",
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
    )
    op.add_column(
        "expenses",
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "expenses",
        sa.Column("cancellation_reason", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "expenses", sa.Column("created_by_user_id", sa.Integer(), nullable=True)
    )
    op.add_column(
        "expenses", sa.Column("updated_by_user_id", sa.Integer(), nullable=True)
    )
    op.add_column(
        "expenses",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_foreign_key(
        "fk_expenses_created_by_user_id",
        "expenses",
        "users",
        ["created_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_expenses_updated_by_user_id",
        "expenses",
        "users",
        ["updated_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        op.f("ix_expenses_created_by_user_id"),
        "expenses",
        ["created_by_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_expenses_business_date",
        "expenses",
        ["business_id", "expense_date"],
        unique=False,
    )
    op.create_index(
        "ix_expenses_business_category",
        "expenses",
        ["business_id", "category"],
        unique=False,
    )
    op.create_index(
        "ix_expenses_business_status",
        "expenses",
        ["business_id", "status"],
        unique=False,
    )
    op.drop_constraint("ck_expenses_amount_nonneg", "expenses", type_="check")
    op.create_check_constraint("ck_expenses_amount_pos", "expenses", "amount > 0")
    op.create_check_constraint(
        "ck_expenses_status", "expenses", "status IN ('active', 'cancelled')"
    )


def downgrade() -> None:
    """Revert expense extensions and indexes."""
    op.drop_constraint("ck_expenses_status", "expenses", type_="check")
    op.drop_constraint("ck_expenses_amount_pos", "expenses", type_="check")
    op.create_check_constraint("ck_expenses_amount_nonneg", "expenses", "amount >= 0")
    op.drop_index("ix_expenses_business_status", table_name="expenses")
    op.drop_index("ix_expenses_business_category", table_name="expenses")
    op.drop_index("ix_expenses_business_date", table_name="expenses")
    op.drop_index(op.f("ix_expenses_created_by_user_id"), table_name="expenses")
    op.drop_constraint("fk_expenses_updated_by_user_id", "expenses", type_="foreignkey")
    op.drop_constraint("fk_expenses_created_by_user_id", "expenses", type_="foreignkey")
    op.drop_column("expenses", "updated_at")
    op.drop_column("expenses", "updated_by_user_id")
    op.drop_column("expenses", "created_by_user_id")
    op.drop_column("expenses", "cancellation_reason")
    op.drop_column("expenses", "cancelled_at")
    op.drop_column("expenses", "is_active")
    op.drop_column("expenses", "status")
    op.drop_column("expenses", "notes")
    op.drop_column("expenses", "receipt_url")
    op.drop_column("expenses", "reference_number")
    op.drop_column("expenses", "vendor_name")
    op.drop_column("expenses", "title")
