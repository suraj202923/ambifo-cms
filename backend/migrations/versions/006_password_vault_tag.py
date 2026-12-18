"""add tag to password vault entries

Revision ID: 006_password_vault_tag
Revises: 005_rename_aws_password_category
Create Date: 2026-12-18
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "006_password_vault_tag"
down_revision: Union[str, None] = "005_rename_aws_password_category"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("password_vault_entries")}
    if "tag" not in columns:
        op.add_column("password_vault_entries", sa.Column("tag", sa.String(120), nullable=True))


def downgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("password_vault_entries")}
    if "tag" in columns:
        op.drop_column("password_vault_entries", "tag")
