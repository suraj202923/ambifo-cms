from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base

JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")


class UsersRef(Base):
    __tablename__ = "users_ref"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    crm_user_id: Mapped[int | None] = mapped_column(Integer, unique=True, nullable=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )


class MicrosoftConnection(Base):
    __tablename__ = "microsoft_connections"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_ref_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("users_ref.id", ondelete="CASCADE"), unique=True, index=True
    )
    aad_user_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tenant_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    email: Mapped[str] = mapped_column(String(320))
    access_token_enc: Mapped[str] = mapped_column(Text)
    refresh_token_enc: Mapped[str] = mapped_column(Text)
    scopes: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32), server_default=text("'active'"))
    connected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )
    disconnected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OAuthState(Base):
    __tablename__ = "oauth_states"

    state: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_ref_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users_ref.id", ondelete="CASCADE"))
    code_verifier: Mapped[str] = mapped_column(Text)
    redirect_uri: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Meeting(Base):
    __tablename__ = "meetings"
    __table_args__ = (
        UniqueConstraint("calendar_event_id", "user_ref_id", name="uq_meeting_event_user"),
        Index("ix_meetings_status_next_poll", "status", "next_poll_at"),
        Index("ix_meetings_end_at", "end_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_ref_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("users_ref.id", ondelete="CASCADE"), index=True
    )
    calendar_event_id: Mapped[str] = mapped_column(String(512))
    event_series_id: Mapped[str | None] = mapped_column(String(512), nullable=True)
    online_meeting_id: Mapped[str | None] = mapped_column(String(512), nullable=True)
    join_web_url_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    subject: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    organizer_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    status: Mapped[str] = mapped_column(String(32), server_default=text("'DISCOVERED'"))
    blocked_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    capture_attempts: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    next_poll_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consent_acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )


class MeetingParticipant(Base):
    __tablename__ = "meeting_participants"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    meeting_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("meetings.id", ondelete="CASCADE"), index=True
    )
    email: Mapped[str] = mapped_column(String(320))
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(32), server_default=text("'unknown'"))


class Transcript(Base):
    __tablename__ = "transcripts"
    __table_args__ = (
        UniqueConstraint("meeting_id", "graph_transcript_id", "content_sha256", name="uq_transcript_content"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    meeting_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("meetings.id", ondelete="CASCADE"), index=True
    )
    graph_transcript_id: Mapped[str] = mapped_column(String(512))
    call_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    content_correlation_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    content_format: Mapped[str] = mapped_column(String(64))
    speaker_attributed: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    content_sha256: Mapped[str] = mapped_column(String(64))
    provider_ref: Mapped[str] = mapped_column(String(128), server_default=text("'microsoft-teams-graph'"))
    language: Mapped[str] = mapped_column(String(32), server_default=text("'und'"))
    review_status: Mapped[str] = mapped_column(String(32), server_default=text("'pending'"))
    reviewed_by_user_ref_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users_ref.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_date_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_date_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    transcript_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("transcripts.id", ondelete="CASCADE"), index=True
    )
    seq: Mapped[int] = mapped_column(Integer)
    start_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    speaker_label: Mapped[str] = mapped_column(String(255), server_default=text("'Unknown'"))
    speaker_confidence: Mapped[str] = mapped_column(String(32), server_default=text("'unknown'"))
    is_edited: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    original_speaker_label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    original_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    text: Mapped[str] = mapped_column(Text)


class SummaryVersion(Base):
    __tablename__ = "summary_versions"
    __table_args__ = (UniqueConstraint("meeting_id", "version", name="uq_summary_meeting_version"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    meeting_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("meetings.id", ondelete="CASCADE"), index=True
    )
    transcript_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("transcripts.id"))
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), server_default=text("'draft'"))
    summary_text: Mapped[str] = mapped_column(Text)
    decisions_json: Mapped[list] = mapped_column(JSON_TYPE, default=list)
    model_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_by_user_ref_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("users_ref.id"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ActionItem(Base):
    __tablename__ = "action_items"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    summary_version_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("summary_versions.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(512))
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    origin: Mapped[str] = mapped_column(String(32))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    segment_refs: Mapped[list] = mapped_column(JSON_TYPE, default=list)
    approval_status: Mapped[str] = mapped_column(String(32), server_default=text("'pending'"))


class CrmMeetingLink(Base):
    __tablename__ = "crm_meeting_links"
    __table_args__ = (UniqueConstraint("meeting_id", "crm_customer_id", name="uq_crm_meeting_link"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    meeting_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("meetings.id", ondelete="CASCADE"), index=True
    )
    crm_customer_id: Mapped[int] = mapped_column(Integer)
    crm_opportunity_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    crm_account_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    crm_contact_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    match_method: Mapped[str] = mapped_column(String(32))
    linked_by_user_ref_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("users_ref.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )


class CrmSyncQueue(Base):
    __tablename__ = "crm_sync_queue"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    meeting_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("meetings.id"), index=True)
    summary_version_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("summary_versions.id"))
    action_item_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("action_items.id"), nullable=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(32), server_default=text("'queued'"))
    attempts: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    remote_task_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    actor_user_ref_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    entity_type: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[UUID] = mapped_column(Uuid)
    action: Mapped[str] = mapped_column(String(64))
    metadata_json: Mapped[dict] = mapped_column(JSON_TYPE, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), index=True
    )
