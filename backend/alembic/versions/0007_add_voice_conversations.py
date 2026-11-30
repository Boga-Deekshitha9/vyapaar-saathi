"""Add voice_conversations table and link voice_requests

Revision ID: 0007_add_voice_conversations
Revises: 0006_extend_expenses
Create Date: 2026-11-28 21:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0007_add_voice_conversations"
down_revision: Union[str, Sequence[str], None] = "0006_extend_expenses"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create voice_conversations table and add conversation_id/idempotency_key to voice_requests."""
    op.create_table(
        "voice_conversations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_uuid", sa.String(length=64), nullable=False),
        sa.Column("business_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "preferred_language",
            sa.String(length=10),
            server_default=sa.text("'en'"),
            nullable=False,
        ),
        sa.Column("detected_language", sa.String(length=10), nullable=True),
        sa.Column(
            "status",
            sa.String(length=30),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column("current_intent", sa.String(length=100), nullable=True),
        sa.Column(
            "pending_state",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "pending_confirmation_id", sa.String(length=64), nullable=True
        ),
        sa.Column(
            "pending_confirmation_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "messages",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "last_idempotency_key", sa.String(length=128), nullable=True
        ),
        sa.Column(
            "last_idempotency_response",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "last_activity_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "expires_at", sa.DateTime(timezone=True), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_voice_conversations_session_uuid"),
        "voice_conversations",
        ["session_uuid"],
        unique=True,
    )
    op.create_index(
        op.f("ix_voice_conversations_business_id"),
        "voice_conversations",
        ["business_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_voice_conversations_user_id"),
        "voice_conversations",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_voice_conversations_business_user",
        "voice_conversations",
        ["business_id", "user_id"],
        unique=False,
    )
    op.create_index(
        "ix_voice_conversations_expires_at",
        "voice_conversations",
        ["expires_at"],
        unique=False,
    )

    op.add_column(
        "voice_requests",
        sa.Column("conversation_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "voice_requests",
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
    )
    op.create_foreign_key(
        "fk_voice_requests_conversation_id",
        "voice_requests",
        "voice_conversations",
        ["conversation_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        op.f("ix_voice_requests_conversation_id"),
        "voice_requests",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_voice_requests_idempotency_key"),
        "voice_requests",
        ["idempotency_key"],
        unique=False,
    )


def downgrade() -> None:
    """Revert voice_conversations and voice_requests links."""
    op.drop_index(
        op.f("ix_voice_requests_idempotency_key"), table_name="voice_requests"
    )
    op.drop_index(
        op.f("ix_voice_requests_conversation_id"), table_name="voice_requests"
    )
    op.drop_constraint(
        "fk_voice_requests_conversation_id", "voice_requests", type_="foreignkey"
    )
    op.drop_column("voice_requests", "idempotency_key")
    op.drop_column("voice_requests", "conversation_id")

    op.drop_index(
        "ix_voice_conversations_expires_at", table_name="voice_conversations"
    )
    op.drop_index(
        "ix_voice_conversations_business_user", table_name="voice_conversations"
    )
    op.drop_index(
        op.f("ix_voice_conversations_user_id"), table_name="voice_conversations"
    )
    op.drop_index(
        op.f("ix_voice_conversations_business_id"),
        table_name="voice_conversations",
    )
    op.drop_index(
        op.f("ix_voice_conversations_session_uuid"),
        table_name="voice_conversations",
    )
    op.drop_table("voice_conversations")
