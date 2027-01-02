"""Billing foundation tables

Revision ID: 010_billing_foundation
Revises: 009_assistone_crm_tasks
Create Date: 2026-03-17
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "010_billing_foundation"
down_revision: Union[str, None] = "009_assistone_crm_tasks"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())

    if "billing_company_settings" not in existing:
        op.create_table(
            "billing_company_settings",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("company_name", sa.String(255), nullable=False, server_default="Ambifo"),
            sa.Column("legal_name", sa.String(255), nullable=True),
            sa.Column("trade_name", sa.String(255), nullable=True),
            sa.Column("gstin", sa.String(30), nullable=True),
            sa.Column("pan", sa.String(20), nullable=True),
            sa.Column("email", sa.String(255), nullable=True),
            sa.Column("phone", sa.String(40), nullable=True),
            sa.Column("website", sa.String(500), nullable=True),
            sa.Column("address_line1", sa.String(255), nullable=True),
            sa.Column("address_line2", sa.String(255), nullable=True),
            sa.Column("city", sa.String(120), nullable=True),
            sa.Column("state", sa.String(120), nullable=True),
            sa.Column("state_code", sa.String(10), nullable=True),
            sa.Column("postal_code", sa.String(40), nullable=True),
            sa.Column("country", sa.String(120), nullable=True),
            sa.Column("logo_url", sa.String(1000), nullable=True),
            sa.Column("invoice_prefix", sa.String(20), nullable=False, server_default="AMB"),
            sa.Column("estimate_prefix", sa.String(20), nullable=False, server_default="EST"),
            sa.Column("credit_note_prefix", sa.String(20), nullable=False, server_default="CN"),
            sa.Column("debit_note_prefix", sa.String(20), nullable=False, server_default="DN"),
            sa.Column("payment_prefix", sa.String(20), nullable=False, server_default="RCPT"),
            sa.Column("fiscal_year_start_month", sa.Integer(), nullable=False, server_default="4"),
            sa.Column("default_currency", sa.String(10), nullable=False, server_default="INR"),
            sa.Column("payment_terms_days", sa.Integer(), nullable=False, server_default="30"),
            sa.Column("invoice_terms", sa.Text(), nullable=True),
            sa.Column("payment_instructions", sa.Text(), nullable=True),
            sa.Column("bank_name", sa.String(160), nullable=True),
            sa.Column("bank_account_name", sa.String(255), nullable=True),
            sa.Column("bank_account_number", sa.String(80), nullable=True),
            sa.Column("bank_ifsc", sa.String(40), nullable=True),
            sa.Column("bank_swift", sa.String(40), nullable=True),
            sa.Column("updated_by", sa.String(120), nullable=True),
        )

    if "billing_currencies" not in existing:
        op.create_table(
            "billing_currencies",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("code", sa.String(10), nullable=False),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("symbol", sa.String(16), nullable=True),
            sa.Column("precision", sa.Integer(), nullable=False, server_default="2"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        )
        op.create_index("ix_billing_currencies_code", "billing_currencies", ["code"], unique=True)

    if "billing_exchange_rates" not in existing:
        op.create_table(
            "billing_exchange_rates",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("base_currency", sa.String(10), nullable=False),
            sa.Column("quote_currency", sa.String(10), nullable=False),
            sa.Column("rate", sa.Numeric(18, 8), nullable=False),
            sa.Column("effective_at", sa.Date(), nullable=False),
            sa.Column("source", sa.String(80), nullable=False, server_default="manual"),
            sa.Column("created_by", sa.String(120), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.UniqueConstraint("base_currency", "quote_currency", "effective_at", "source", name="uq_billing_exchange_rate"),
        )
        op.create_index("ix_billing_exchange_rates_base_currency", "billing_exchange_rates", ["base_currency"])
        op.create_index("ix_billing_exchange_rates_quote_currency", "billing_exchange_rates", ["quote_currency"])
        op.create_index("ix_billing_exchange_rates_effective_at", "billing_exchange_rates", ["effective_at"])

    if "billing_sequences" not in existing:
        op.create_table(
            "billing_sequences",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("document_type", sa.String(40), nullable=False),
            sa.Column("fiscal_year", sa.String(20), nullable=False),
            sa.Column("prefix", sa.String(30), nullable=False),
            sa.Column("next_number", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("padding", sa.Integer(), nullable=False, server_default="4"),
            sa.UniqueConstraint("document_type", "fiscal_year", name="uq_billing_sequence_doc_year"),
        )

    if "billing_audit_logs" not in existing:
        op.create_table(
            "billing_audit_logs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("entity_type", sa.String(60), nullable=False),
            sa.Column("entity_id", sa.String(64), nullable=False),
            sa.Column("action", sa.String(60), nullable=False),
            sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("actor_username", sa.String(120), nullable=True),
            sa.Column("old_values_json", sa.Text(), nullable=True),
            sa.Column("new_values_json", sa.Text(), nullable=True),
            sa.Column("details", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_billing_audit_logs_entity_type", "billing_audit_logs", ["entity_type"])
        op.create_index("ix_billing_audit_logs_entity_id", "billing_audit_logs", ["entity_id"])
        op.create_index("ix_billing_audit_logs_action", "billing_audit_logs", ["action"])


def downgrade() -> None:
    op.drop_index("ix_billing_audit_logs_action", table_name="billing_audit_logs")
    op.drop_index("ix_billing_audit_logs_entity_id", table_name="billing_audit_logs")
    op.drop_index("ix_billing_audit_logs_entity_type", table_name="billing_audit_logs")
    op.drop_table("billing_audit_logs")
    op.drop_table("billing_sequences")
    op.drop_index("ix_billing_exchange_rates_effective_at", table_name="billing_exchange_rates")
    op.drop_index("ix_billing_exchange_rates_quote_currency", table_name="billing_exchange_rates")
    op.drop_index("ix_billing_exchange_rates_base_currency", table_name="billing_exchange_rates")
    op.drop_table("billing_exchange_rates")
    op.drop_index("ix_billing_currencies_code", table_name="billing_currencies")
    op.drop_table("billing_currencies")
    op.drop_table("billing_company_settings")
