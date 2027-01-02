"""Invoice management phase 2

Revision ID: 011_billing_invoice_phase2
Revises: 010_billing_foundation
Create Date: 2026-03-17
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "011_billing_invoice_phase2"
down_revision: Union[str, None] = "010_billing_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(inspector, table: str, column: str) -> bool:
    return column in {c["name"] for c in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "invoices" in tables:
        additions = [
            ("currency_code", sa.Column("currency_code", sa.String(10), nullable=False, server_default="INR")),
            ("exchange_rate", sa.Column("exchange_rate", sa.Numeric(18, 8), nullable=False, server_default="1")),
            ("tax_type", sa.Column("tax_type", sa.String(30), nullable=False, server_default="intra_state")),
            ("place_of_supply", sa.Column("place_of_supply", sa.String(120), nullable=True)),
            ("gst_treatment", sa.Column("gst_treatment", sa.String(80), nullable=True)),
            ("is_tax_inclusive", sa.Column("is_tax_inclusive", sa.Boolean(), nullable=False, server_default=sa.false())),
            ("discount_total", sa.Column("discount_total", sa.Numeric(18, 2), nullable=False, server_default="0")),
            ("finalized_at", sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True)),
            ("sent_at", sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True)),
            ("voided_at", sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True)),
            ("void_reason", sa.Column("void_reason", sa.Text(), nullable=True)),
        ]
        for name, col in additions:
            if not _has_column(inspector, "invoices", name):
                op.add_column("invoices", col)

    if "billing_invoice_items" not in tables:
        op.create_table(
            "billing_invoice_items",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False),
            sa.Column("description", sa.String(500), nullable=False),
            sa.Column("hsn_sac", sa.String(30), nullable=True),
            sa.Column("quantity", sa.Numeric(18, 4), nullable=False, server_default="1"),
            sa.Column("unit_price", sa.Numeric(18, 2), nullable=False, server_default="0"),
            sa.Column("discount_amount", sa.Numeric(18, 2), nullable=False, server_default="0"),
            sa.Column("tax_rate", sa.Numeric(7, 4), nullable=False, server_default="0"),
            sa.Column("tax_amount", sa.Numeric(18, 2), nullable=False, server_default="0"),
            sa.Column("line_total", sa.Numeric(18, 2), nullable=False, server_default="0"),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        )
        op.create_index("ix_billing_invoice_items_invoice_id", "billing_invoice_items", ["invoice_id"])

    if "billing_invoice_taxes" not in tables:
        op.create_table(
            "billing_invoice_taxes",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False),
            sa.Column("item_id", sa.Integer(), sa.ForeignKey("billing_invoice_items.id", ondelete="CASCADE"), nullable=True),
            sa.Column("tax_name", sa.String(60), nullable=False),
            sa.Column("tax_type", sa.String(30), nullable=False),
            sa.Column("rate", sa.Numeric(7, 4), nullable=False, server_default="0"),
            sa.Column("taxable_amount", sa.Numeric(18, 2), nullable=False, server_default="0"),
            sa.Column("tax_amount", sa.Numeric(18, 2), nullable=False, server_default="0"),
        )
        op.create_index("ix_billing_invoice_taxes_invoice_id", "billing_invoice_taxes", ["invoice_id"])
        op.create_index("ix_billing_invoice_taxes_item_id", "billing_invoice_taxes", ["item_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "billing_invoice_taxes" in tables:
        op.drop_index("ix_billing_invoice_taxes_item_id", table_name="billing_invoice_taxes")
        op.drop_index("ix_billing_invoice_taxes_invoice_id", table_name="billing_invoice_taxes")
        op.drop_table("billing_invoice_taxes")
    if "billing_invoice_items" in tables:
        op.drop_index("ix_billing_invoice_items_invoice_id", table_name="billing_invoice_items")
        op.drop_table("billing_invoice_items")
    if "invoices" in tables:
        for col in [
            "void_reason",
            "voided_at",
            "sent_at",
            "finalized_at",
            "discount_total",
            "is_tax_inclusive",
            "gst_treatment",
            "place_of_supply",
            "tax_type",
            "exchange_rate",
            "currency_code",
        ]:
            if _has_column(inspector, "invoices", col):
                op.drop_column("invoices", col)
