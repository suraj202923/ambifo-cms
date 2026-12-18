"""password vault entries

Revision ID: 004_password_vault
Revises: 003_discovery
Create Date: 2026-12-18
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "004_password_vault"
down_revision: Union[str, None] = "003_discovery"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if "password_vault_entries" in set(sa.inspect(op.get_bind()).get_table_names()):
        return
    op.create_table(
        "password_vault_entries",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "owner_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(120), nullable=True),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("username", sa.String(255), nullable=True),
        sa.Column("password_encrypted", sa.Text(), nullable=False),
        sa.Column("website", sa.String(500), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_password_vault_entries_owner_id", "password_vault_entries", ["owner_id"])
    op.create_index("ix_password_vault_entries_category", "password_vault_entries", ["category"])


def downgrade() -> None:
    if "password_vault_entries" in set(sa.inspect(op.get_bind()).get_table_names()):
        op.drop_table("password_vault_entries")
