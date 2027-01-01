import tempfile
from pathlib import Path
from typing import Any, Callable

import httpx
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.database import Base, build_engine, build_session_factory, get_db
from app.main import create_app
from app.security.service_auth import sign_service_jwt
from app.services.http import get_http_client


class Phase4Harness:
    def __init__(self, handler: Callable[[httpx.Request], httpx.Response]) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        db_path = (Path(self.tmpdir.name) / "phase4.db").as_posix()
        self.settings = Settings(
            _env_file=None,
            environment="local",
            database_url=f"sqlite+pysqlite:///{db_path}",
            oauth_client_id="assistone-test-client",
            oauth_client_secret="test-only-secret",  # type: ignore[arg-type]
            oauth_authority="https://login.example.test",
            graph_base_url="https://graph.example.test/v1.0",
            ui_redirect_url="http://localhost:8000/ui/connection",
            token_encryption_key=Fernet.generate_key().decode("ascii"),  # type: ignore[arg-type]
        )
        self.engine = build_engine(self.settings)
        Base.metadata.create_all(self.engine)
        self.factory = build_session_factory(self.engine)
        self.http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        self.app = create_app(self.settings)

        def override_db():
            db = self.factory()
            try:
                yield db
            finally:
                db.close()

        async def override_http_client():
            yield self.http_client

        self.app.dependency_overrides[get_db] = override_db
        self.app.dependency_overrides[get_settings] = lambda: self.settings
        self.app.dependency_overrides[get_http_client] = override_http_client
        self.client = TestClient(self.app)

    def headers(
        self,
        crm_user_id: int = 1,
        is_admin: bool = False,
        *,
        email: str = "owner@ambifo.com",
        assignee_customer_ids: list[int] | None = None,
    ) -> dict[str, str]:
        token = sign_service_jwt(
            {
                "crm_user_id": crm_user_id,
                "email": email,
                "is_admin": is_admin,
                "assignee_customer_ids": assignee_customer_ids or [],
            },
            self.settings.service_signing_key.get_secret_value(),
        )
        return {"Authorization": f"Bearer {token}"}

    def close(self) -> None:
        self.client.close()
        self.http_client = None  # type: ignore[assignment]
        self.engine.dispose()
        self.tmpdir.cleanup()


def graph_event(
    event_id: str,
    start: str = "2026-12-30T14:00:00",
    time_zone: str = "UTC",
    join_url: str | None = "https://teams.microsoft.com/l/meetup-join/19%3Ameeting%40thread.v2/0",
    event_type: str = "singleInstance",
    is_cancelled: bool = False,
    subject: str | None = "Customer call",
) -> dict[str, Any]:
    event: dict[str, Any] = {
        "id": event_id,
        "type": event_type,
        "subject": subject,
        "start": {"dateTime": start, "timeZone": time_zone},
        "end": {"dateTime": "2026-12-30T14:45:00", "timeZone": time_zone},
        "organizer": {"emailAddress": {"address": "owner@contoso.com"}},
        "attendees": [{"emailAddress": {"address": "client@example.com"}}],
        "isCancelled": is_cancelled,
    }
    if join_url:
        event["onlineMeeting"] = {"joinWebUrl": join_url}
    return event


def default_token_response(access_token: str = "access-secret", refresh_token: str = "refresh-secret") -> dict[str, Any]:
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "expires_in": 3600,
        "scope": "openid profile User.Read offline_access Calendars.Read OnlineMeetings.Read OnlineMeetingTranscript.Read.All",
    }
