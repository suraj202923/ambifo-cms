"""enterprise password vault: sharing, rotation, totp, audit

Revision ID: 007_password_vault_enterprise
Revises: 006_password_vault_tag
Create Date: 2026-12-18
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "007_password_vault_enterprise"
down_revision: Union[str, None] = "006_password_vault_tag"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def _tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    if "password_vault_entries" in _tables():
        columns = _columns("password_vault_entries")
        if "updated_by" not in columns:
            op.add_column("password_vault_entries", sa.Column("updated_by", sa.String(120), nullable=True))
        if "totp_secret_encrypted" not in columns:
            op.add_column("password_vault_entries", sa.Column("totp_secret_encrypted", sa.Text(), nullable=True))
        if "password_updated_at" not in columns:
            op.add_column(
                "password_vault_entries",
                sa.Column("password_updated_at", sa.DateTime(timezone=True), nullable=True),
            )
        if "rotation_days" not in columns:
            op.add_column(
                "password_vault_entries",
                sa.Column("rotation_days", sa.Integer(), nullable=False, server_default="90"),
            )

    if "password_vault_shares" not in _tables():
        op.create_table(
            "password_vault_shares",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "entry_id",
                sa.Integer(),
                sa.ForeignKey("password_vault_entries.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("permission", sa.String(20), nullable=False, server_default="view"),
            sa.Column("created_by", sa.String(120), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("entry_id", "user_id", name="uq_password_share_entry_user"),
        )
        op.create_index("ix_password_vault_shares_entry_id", "password_vault_shares", ["entry_id"])
        op.create_index("ix_password_vault_shares_user_id", "password_vault_shares", ["user_id"])

    if "password_vault_audit_logs" not in _tables():
        op.create_table(
            "password_vault_audit_logs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("entry_id", sa.Integer(), nullable=True),
            sa.Column("entry_title", sa.String(255), nullable=False),
            sa.Column("action", sa.String(40), nullable=False),
            sa.Column("actor_id", sa.Integer(), nullable=True),
            sa.Column("actor", sa.String(120), nullable=True),
            sa.Column("target", sa.String(255), nullable=True),
            sa.Column("detail", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_password_vault_audit_logs_entry_id", "password_vault_audit_logs", ["entry_id"])
        op.create_index("ix_password_vault_audit_logs_action", "password_vault_audit_logs", ["action"])
        op.create_index("ix_password_vault_audit_logs_actor_id", "password_vault_audit_logs", ["actor_id"])
        op.create_index("ix_password_vault_audit_logs_created_at", "password_vault_audit_logs", ["created_at"])


def downgrade() -> None:
    for table in ("password_vault_audit_logs", "password_vault_shares"):
        if table in _tables():
            op.drop_table(table)
    if "password_vault_entries" in _tables():
        for column in ("rotation_days", "password_updated_at", "totp_secret_encrypted", "updated_by"):
            if column in _columns("password_vault_entries"):
                op.drop_column("password_vault_entries", column)
