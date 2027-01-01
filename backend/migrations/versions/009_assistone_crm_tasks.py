"""AssistOne integration: CRM-owned tasks

Revision ID: 009_assistone_crm_tasks
Revises: 008_service_operations
Create Date: 2026-12-31
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "009_assistone_crm_tasks"
down_revision: Union[str, None] = "008_service_operations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    existing = set(sa.inspect(op.get_bind()).get_table_names())
    if "crm_tasks" in existing:
        return
    op.create_table(
        "crm_tasks",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="open"),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source", sa.String(32), nullable=False, server_default="manual"),
        sa.Column("source_meeting_id", sa.String(64), nullable=True),
        sa.Column("source_version_id", sa.String(64), nullable=True),
        sa.Column("source_action_item_id", sa.String(64), nullable=True),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("approved_by", sa.String(80), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.UniqueConstraint("idempotency_key", name="uq_crm_tasks_idempotency_key"),
    )
    op.create_index("ix_crm_tasks_customer_id", "crm_tasks", ["customer_id"])
    op.create_index("ix_crm_tasks_idempotency_key", "crm_tasks", ["idempotency_key"])
    op.create_index("ix_crm_tasks_source_meeting_id", "crm_tasks", ["source_meeting_id"])


def downgrade() -> None:
    op.drop_table("crm_tasks")
