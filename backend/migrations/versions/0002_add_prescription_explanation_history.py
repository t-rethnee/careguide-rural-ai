"""Add consent-based prescription explanation history.

Revision ID: 0002_prescription_history
Revises: 0001_conversation_history
Create Date: 2026-12-03
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0002_prescription_history"
down_revision = "0001_conversation_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "prescription_explanation_history",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("confirmed_details", postgresql.JSONB(), nullable=False),
        sa.Column("explanation_bangla", sa.Text(), nullable=False),
        sa.Column("medicine_explanations", postgresql.JSONB(), nullable=False),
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
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_prescription_explanation_history_user_created",
        "prescription_explanation_history",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    raise RuntimeError(
        "This migration is forward-only to protect user-consented prescription history. "
        "Back up and explicitly archive user data before planning a destructive rollback."
    )
