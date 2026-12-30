from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "users_ref",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("crm_user_id", sa.Integer(), nullable=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("is_admin", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("crm_user_id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_ref_email", "users_ref", ["email"])

    op.create_table(
        "microsoft_connections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_ref_id", sa.Uuid(), nullable=False),
        sa.Column("aad_user_id", sa.String(128), nullable=True),
        sa.Column("tenant_id", sa.String(128), nullable=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("access_token_enc", sa.Text(), nullable=False),
        sa.Column("refresh_token_enc", sa.Text(), nullable=False),
        sa.Column("scopes", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(32), server_default=sa.text("'active'"), nullable=False),
        sa.Column("connected_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("disconnected_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_ref_id"], ["users_ref.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_ref_id"),
    )
    op.create_index("ix_microsoft_connections_user_ref_id", "microsoft_connections", ["user_ref_id"])

    op.create_table(
        "oauth_states",
        sa.Column("state", sa.String(128), nullable=False),
        sa.Column("user_ref_id", sa.Uuid(), nullable=False),
        sa.Column("code_verifier", sa.Text(), nullable=False),
        sa.Column("redirect_uri", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_ref_id"], ["users_ref.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("state"),
    )

    op.create_table(
        "meetings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_ref_id", sa.Uuid(), nullable=False),
        sa.Column("calendar_event_id", sa.String(512), nullable=False),
        sa.Column("event_series_id", sa.String(512), nullable=True),
        sa.Column("online_meeting_id", sa.String(512), nullable=True),
        sa.Column("join_web_url_hash", sa.String(64), nullable=True),
        sa.Column("subject", sa.String(1024), nullable=True),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("organizer_email", sa.String(320), nullable=True),
        sa.Column("status", sa.String(32), server_default=sa.text("'DISCOVERED'"), nullable=False),
        sa.Column("blocked_code", sa.String(64), nullable=True),
        sa.Column("capture_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("next_poll_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consent_acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["user_ref_id"], ["users_ref.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("calendar_event_id", "user_ref_id", name="uq_meeting_event_user"),
    )
    op.create_index("ix_meetings_user_ref_id", "meetings", ["user_ref_id"])
    op.create_index("ix_meetings_join_web_url_hash", "meetings", ["join_web_url_hash"])
    op.create_index("ix_meetings_status_next_poll", "meetings", ["status", "next_poll_at"])
    op.create_index("ix_meetings_end_at", "meetings", ["end_at"])

    op.create_table(
        "meeting_participants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("meeting_id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("role", sa.String(32), server_default=sa.text("'unknown'"), nullable=False),
        sa.ForeignKeyConstraint(["meeting_id"], ["meetings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_meeting_participants_meeting_id", "meeting_participants", ["meeting_id"])

    op.create_table(
        "transcripts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("meeting_id", sa.Uuid(), nullable=False),
        sa.Column("graph_transcript_id", sa.String(512), nullable=False),
        sa.Column("call_id", sa.String(128), nullable=True),
        sa.Column("content_correlation_id", sa.String(128), nullable=True),
        sa.Column("content_format", sa.String(64), nullable=False),
        sa.Column("speaker_attributed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("s3_key", sa.Text(), nullable=True),
        sa.Column("created_date_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_date_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fetched_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["meeting_id"], ["meetings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("meeting_id", "graph_transcript_id", "content_sha256", name="uq_transcript_content"),
    )
    op.create_index("ix_transcripts_meeting_id", "transcripts", ["meeting_id"])

    op.create_table(
        "transcript_segments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("transcript_id", sa.Uuid(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("start_ms", sa.Integer(), nullable=True),
        sa.Column("end_ms", sa.Integer(), nullable=True),
        sa.Column("speaker_label", sa.String(255), server_default=sa.text("'Unknown'"), nullable=False),
        sa.Column("speaker_confidence", sa.String(32), server_default=sa.text("'unknown'"), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["transcript_id"], ["transcripts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_transcript_segments_transcript_id", "transcript_segments", ["transcript_id"])

    op.create_table(
        "summary_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("meeting_id", sa.Uuid(), nullable=False),
        sa.Column("transcript_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), server_default=sa.text("'draft'"), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("decisions_json", JSON_TYPE, nullable=False),
        sa.Column("model_ref", sa.String(255), nullable=True),
        sa.Column("prompt_version", sa.String(64), nullable=True),
        sa.Column("approved_by_user_ref_id", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["meeting_id"], ["meetings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["transcript_id"], ["transcripts.id"]),
        sa.ForeignKeyConstraint(["approved_by_user_ref_id"], ["users_ref.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("meeting_id", "version", name="uq_summary_meeting_version"),
    )
    op.create_index("ix_summary_versions_meeting_id", "summary_versions", ["meeting_id"])

    op.create_table(
        "action_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("summary_version_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("owner_email", sa.String(320), nullable=True),
        sa.Column("origin", sa.String(32), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("segment_refs", JSON_TYPE, nullable=False),
        sa.Column("approval_status", sa.String(32), server_default=sa.text("'pending'"), nullable=False),
        sa.ForeignKeyConstraint(["summary_version_id"], ["summary_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_action_items_summary_version_id", "action_items", ["summary_version_id"])

    op.create_table(
        "crm_meeting_links",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("meeting_id", sa.Uuid(), nullable=False),
        sa.Column("crm_customer_id", sa.Integer(), nullable=False),
        sa.Column("match_method", sa.String(32), nullable=False),
        sa.Column("linked_by_user_ref_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["meeting_id"], ["meetings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["linked_by_user_ref_id"], ["users_ref.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("meeting_id", "crm_customer_id", name="uq_crm_meeting_link"),
    )
    op.create_index("ix_crm_meeting_links_meeting_id", "crm_meeting_links", ["meeting_id"])

    op.create_table(
        "crm_sync_queue",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("meeting_id", sa.Uuid(), nullable=False),
        sa.Column("summary_version_id", sa.Uuid(), nullable=False),
        sa.Column("action_item_id", sa.Uuid(), nullable=True),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("status", sa.String(32), server_default=sa.text("'queued'"), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["meeting_id"], ["meetings.id"]),
        sa.ForeignKeyConstraint(["summary_version_id"], ["summary_versions.id"]),
        sa.ForeignKeyConstraint(["action_item_id"], ["action_items.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_crm_sync_queue_meeting_id", "crm_sync_queue", ["meeting_id"])
    op.create_index("ix_crm_sync_queue_idempotency_key", "crm_sync_queue", ["idempotency_key"])

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_ref_id", sa.Uuid(), nullable=True),
        sa.Column("entity_type", sa.String(64), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("metadata_json", JSON_TYPE, nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_events_occurred_at", "audit_events", ["occurred_at"])


def downgrade() -> None:
    for table in (
        "audit_events",
        "crm_sync_queue",
        "crm_meeting_links",
        "action_items",
        "summary_versions",
        "transcript_segments",
        "transcripts",
        "meeting_participants",
        "meetings",
        "oauth_states",
        "microsoft_connections",
        "users_ref",
    ):
        op.drop_table(table)
