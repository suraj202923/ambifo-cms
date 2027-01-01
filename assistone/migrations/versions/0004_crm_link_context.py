from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_crm_link_context"
down_revision: str | None = "0003_crm_sync_results"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("crm_meeting_links") as batch:
        batch.add_column(sa.Column("crm_opportunity_id", sa.String(128), nullable=True))
        batch.add_column(sa.Column("crm_account_name", sa.String(255), nullable=True))
        batch.add_column(sa.Column("crm_contact_email", sa.String(320), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("crm_meeting_links") as batch:
        batch.drop_column("crm_contact_email")
        batch.drop_column("crm_account_name")
        batch.drop_column("crm_opportunity_id")
