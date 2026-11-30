"""Extend sales, sale_items, and businesses for billing, snapshots, and invoice sequencing

Revision ID: 0004_extend_sales_and_items
Revises: 0003_extend_stock_movements
Create Date: 2026-11-28 20:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0004_extend_sales_and_items"
down_revision: Union[str, Sequence[str], None] = "0003_extend_stock_movements"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add invoice_sequence to businesses and billing/snapshot fields to sales & sale_items."""
    op.add_column(
        "businesses",
        sa.Column(
            "invoice_sequence",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),
    )

    op.add_column(
        "sales",
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "sales",
        sa.Column(
            "tax_amount",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
    )
    op.add_column(
        "sales",
        sa.Column(
            "amount_paid",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
    )
    op.add_column(
        "sales",
        sa.Column(
            "balance_due",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
    )
    op.add_column(
        "sales",
        sa.Column(
            "sale_status",
            sa.String(length=30),
            server_default=sa.text("'completed'"),
            nullable=False,
        ),
    )
    op.add_column(
        "sales",
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "sales",
        sa.Column("cancellation_reason", sa.String(length=255), nullable=True),
    )
    op.create_foreign_key(
        "fk_sales_created_by_user_id",
        "sales",
        "users",
        ["created_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        op.f("ix_sales_created_by_user_id"),
        "sales",
        ["created_by_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_sales_sale_status"), "sales", ["sale_status"], unique=False
    )
    op.create_check_constraint(
        "ck_sales_tax_nonneg", "sales", "tax_amount >= 0"
    )
    op.create_check_constraint(
        "ck_sales_amount_paid_nonneg", "sales", "amount_paid >= 0"
    )
    op.create_check_constraint(
        "ck_sales_balance_due_nonneg", "sales", "balance_due >= 0"
    )
    op.create_check_constraint(
        "ck_sales_payment_status",
        "sales",
        "payment_status IN ('unpaid', 'partially_paid', 'paid')",
    )
    op.create_check_constraint(
        "ck_sales_sale_status",
        "sales",
        "sale_status IN ('completed', 'cancelled')",
    )

    op.add_column(
        "sale_items",
        sa.Column(
            "product_name_snapshot", sa.String(length=200), nullable=True
        ),
    )
    op.add_column(
        "sale_items",
        sa.Column("unit_snapshot", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "sale_items",
        sa.Column(
            "tax_amount",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_sale_items_tax_nonneg", "sale_items", "tax_amount >= 0"
    )


def downgrade() -> None:
    """Revert billing, snapshot, and invoice_sequence changes."""
    op.drop_constraint("ck_sale_items_tax_nonneg", "sale_items", type_="check")
    op.drop_column("sale_items", "tax_amount")
    op.drop_column("sale_items", "unit_snapshot")
    op.drop_column("sale_items", "product_name_snapshot")

    op.drop_constraint("ck_sales_sale_status", "sales", type_="check")
    op.drop_constraint("ck_sales_payment_status", "sales", type_="check")
    op.drop_constraint("ck_sales_balance_due_nonneg", "sales", type_="check")
    op.drop_constraint("ck_sales_amount_paid_nonneg", "sales", type_="check")
    op.drop_constraint("ck_sales_tax_nonneg", "sales", type_="check")
    op.drop_index(op.f("ix_sales_sale_status"), table_name="sales")
    op.drop_index(op.f("ix_sales_created_by_user_id"), table_name="sales")
    op.drop_constraint("fk_sales_created_by_user_id", "sales", type_="foreignkey")
    op.drop_column("sales", "cancellation_reason")
    op.drop_column("sales", "cancelled_at")
    op.drop_column("sales", "sale_status")
    op.drop_column("sales", "balance_due")
    op.drop_column("sales", "amount_paid")
    op.drop_column("sales", "tax_amount")
    op.drop_column("sales", "created_by_user_id")

    op.drop_column("businesses", "invoice_sequence")
