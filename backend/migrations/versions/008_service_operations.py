"""service operations: incidents and change records

Revision ID: 008_service_operations
Revises: 007_password_vault_enterprise
Create Date: 2026-12-26
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "008_service_operations"
down_revision: Union[str, None] = "007_password_vault_enterprise"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    existing = _tables()

    if "service_incidents" not in existing:
        op.create_table(
            "service_incidents",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("incident_number", sa.String(40), nullable=False),
            sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="CASCADE"), nullable=False),
            sa.Column("service_id", sa.Integer(), sa.ForeignKey("managed_services.id", ondelete="SET NULL"), nullable=True),
            sa.Column("title", sa.String(200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("category", sa.String(80), nullable=True),
            sa.Column("priority_code", sa.String(20), nullable=False, server_default="P3"),
            sa.Column("priority_label", sa.String(80), nullable=True),
            sa.Column("status", sa.String(30), nullable=False, server_default="open"),
            sa.Column("reported_by", sa.String(120), nullable=True),
            sa.Column("assigned_to", sa.String(120), nullable=True),
            sa.Column("reported_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("response_due_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("response_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("resolution_due_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("response_sla_met", sa.Boolean(), nullable=True),
            sa.Column("resolution_sla_met", sa.Boolean(), nullable=True),
            sa.Column("root_cause", sa.Text(), nullable=True),
            sa.Column("resolution_notes", sa.Text(), nullable=True),
            sa.Column("sla_profile_code", sa.String(80), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
        )
        op.create_index("ix_service_incidents_incident_number", "service_incidents", ["incident_number"], unique=True)
        op.create_index("ix_service_incidents_customer_id", "service_incidents", ["customer_id"])
        op.create_index("ix_service_incidents_service_id", "service_incidents", ["service_id"])
        op.create_index("ix_service_incidents_title", "service_incidents", ["title"])
        op.create_index("ix_service_incidents_priority_code", "service_incidents", ["priority_code"])
        op.create_index("ix_service_incidents_status", "service_incidents", ["status"])

    if "service_change_records" not in existing:
        op.create_table(
            "service_change_records",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("change_number", sa.String(40), nullable=False),
            sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="CASCADE"), nullable=False),
            sa.Column("service_id", sa.Integer(), sa.ForeignKey("managed_services.id", ondelete="SET NULL"), nullable=True),
            sa.Column("title", sa.String(200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("change_type", sa.String(80), nullable=False, server_default="Standard"),
            sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
            sa.Column("risk_level", sa.String(20), nullable=True),
            sa.Column("requested_by", sa.String(120), nullable=True),
            sa.Column("assigned_to", sa.String(120), nullable=True),
            sa.Column("approval_body", sa.String(160), nullable=True),
            sa.Column("approval_status", sa.String(30), nullable=False, server_default="pending"),
            sa.Column("approved_by", sa.String(120), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("requested_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("implementation_plan", sa.Text(), nullable=True),
            sa.Column("rollback_plan", sa.Text(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
        )
        op.create_index("ix_service_change_records_change_number", "service_change_records", ["change_number"], unique=True)
        op.create_index("ix_service_change_records_customer_id", "service_change_records", ["customer_id"])
        op.create_index("ix_service_change_records_service_id", "service_change_records", ["service_id"])
        op.create_index("ix_service_change_records_title", "service_change_records", ["title"])
        op.create_index("ix_service_change_records_change_type", "service_change_records", ["change_type"])
        op.create_index("ix_service_change_records_status", "service_change_records", ["status"])


def downgrade() -> None:
    op.drop_table("service_change_records")
    op.drop_table("service_incidents")
