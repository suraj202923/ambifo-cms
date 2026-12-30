from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select

from app.models import Meeting, MicrosoftConnection, UsersRef
from app.security.tokens import encrypt_secret

from .phase4_helpers import Phase4Harness

ATTRIBUTED_VTT = """WEBVTT

00:00:01.000 --> 00:00:04.000
<v Alice Smith>Hello everyone, let's review the renewal.

00:00:04.500 --> 00:00:07.250
<v Bob Jones>Agree. I will send the updated proposal.
"""

UNATTRIBUTED_TEXT = """Hello everyone, let's review the renewal.
Agree. I will send the updated proposal.
"""


def make_capture_harness(handler, *, capture_retry_base_seconds: int = 5) -> Phase4Harness:
    harness = Phase4Harness(handler)
    harness.settings.capture_retry_base_seconds = capture_retry_base_seconds
    return harness


def seed_capture_meeting(
    harness: Phase4Harness,
    *,
    end_at: datetime | None = None,
    consent: bool = True,
    online_meeting_id: str | None = "online-1",
    status: str = "DISCOVERED",
    blocked_code: str | None = None,
    subject: str = "Customer call",
    calendar_event_id: str = "evt-1",
    connection_status: str = "active",
    refresh_token: str = "refresh-secret",
) -> UUID:
    now = datetime.now(timezone.utc)
    meeting_end = end_at or now - timedelta(hours=1)
    with harness.factory() as db:
        user = db.execute(select(UsersRef)).scalar_one_or_none()
        if user is None:
            user = UsersRef(crm_user_id=1, email="owner@ambifo.com")
            db.add(user)
            db.flush()
        connection = db.execute(select(MicrosoftConnection)).scalar_one_or_none()
        if connection is None:
            connection = MicrosoftConnection(
                user_ref_id=user.id,
                email="owner@contoso.com",
                access_token_enc=encrypt_secret("access-secret", harness.settings),
                refresh_token_enc=encrypt_secret(refresh_token, harness.settings),
                scopes="openid profile User.Read offline_access Calendars.Read OnlineMeetings.Read OnlineMeetingTranscript.Read.All",
                expires_at=now + timedelta(hours=1),
                status=connection_status,
            )
            db.add(connection)
        meeting = Meeting(
            user_ref_id=user.id,
            calendar_event_id=calendar_event_id,
            join_web_url_hash="join-hash",
            online_meeting_id=online_meeting_id,
            subject=subject,
            start_at=meeting_end - timedelta(minutes=45),
            end_at=meeting_end,
            status=status,
            blocked_code=blocked_code,
            consent_acknowledged_at=now if consent else None,
        )
        db.add(meeting)
        db.commit()
        return meeting.id
