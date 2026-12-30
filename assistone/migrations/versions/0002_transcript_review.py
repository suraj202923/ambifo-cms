from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_transcript_review"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("transcripts") as batch:
        batch.add_column(sa.Column("provider_ref", sa.String(128), server_default=sa.text("'microsoft-teams-graph'"), nullable=False))
        batch.add_column(sa.Column("language", sa.String(32), server_default=sa.text("'und'"), nullable=False))
        batch.add_column(sa.Column("review_status", sa.String(32), server_default=sa.text("'pending'"), nullable=False))
        batch.add_column(sa.Column("reviewed_by_user_ref_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_foreign_key(
            "fk_transcripts_reviewed_by_user_ref",
            "users_ref",
            ["reviewed_by_user_ref_id"],
            ["id"],
        )
    with op.batch_alter_table("transcript_segments") as batch:
        batch.add_column(sa.Column("is_edited", sa.Boolean(), server_default=sa.text("false"), nullable=False))
        batch.add_column(sa.Column("original_speaker_label", sa.String(255), nullable=True))
        batch.add_column(sa.Column("original_text", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("transcript_segments") as batch:
        batch.drop_column("original_text")
        batch.drop_column("original_speaker_label")
        batch.drop_column("is_edited")
    with op.batch_alter_table("transcripts") as batch:
        batch.drop_column("reviewed_at")
        batch.drop_column("reviewed_by_user_ref_id")
        batch.drop_column("review_status")
        batch.drop_column("language")
        batch.drop_column("provider_ref")
