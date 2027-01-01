from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_crm_sync_results"
down_revision: str | None = "0002_transcript_review"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("crm_sync_queue") as batch:
        batch.add_column(sa.Column("remote_task_id", sa.String(64), nullable=True))
        batch.add_column(sa.Column("synced_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("crm_sync_queue") as batch:
        batch.drop_column("synced_at")
        batch.drop_column("remote_task_id")
