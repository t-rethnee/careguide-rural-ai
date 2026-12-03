"""Add optional facility and conversation context to user reports.

Revision ID: 0003_report_context
Revises: 0002_prescription_history
Create Date: 2026-12-03
"""

from alembic import op
import sqlalchemy as sa


revision = "0003_report_context"
down_revision = "0002_prescription_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("user_reports", sa.Column("facility_id", sa.Integer(), nullable=True))
    op.add_column("user_reports", sa.Column("conversation_id", sa.Integer(), nullable=True))
    op.add_column("user_reports", sa.Column("message_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_user_reports_facility_id_healthcare_facilities",
        "user_reports",
        "healthcare_facilities",
        ["facility_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_user_reports_conversation_id_conversations",
        "user_reports",
        "conversations",
        ["conversation_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_user_reports_message_id_conversation_messages",
        "user_reports",
        "conversation_messages",
        ["message_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        "ck_user_reports_message_requires_conversation",
        "user_reports",
        "message_id IS NULL OR conversation_id IS NOT NULL",
    )
    op.create_index("ix_user_reports_facility_id", "user_reports", ["facility_id"])
    op.create_index("ix_user_reports_conversation_id", "user_reports", ["conversation_id"])
    op.create_index("ix_user_reports_message_id", "user_reports", ["message_id"])


def downgrade() -> None:
    raise RuntimeError(
        "This migration is forward-only to preserve submitted report context. "
        "Plan and approve a data-preserving rollback before removing these fields."
    )
