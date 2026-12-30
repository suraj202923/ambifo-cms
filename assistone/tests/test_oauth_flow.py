import unittest
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import httpx
from sqlalchemy import select

from app.models import AuditEvent, Meeting, MeetingParticipant, MicrosoftConnection, OAuthState

from .phase4_helpers import Phase4Harness, default_token_response, graph_event


class OAuthFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.calls = {"token": 0, "refresh": 0, "calendar": 0}
        self.events = [
            graph_event("evt-teams", subject="Customer call"),
            graph_event("evt-zoom", join_url="https://zoom.us/j/123", subject="External call"),
            graph_event("evt-cancelled", is_cancelled=True, subject="Cancelled call"),
        ]

        def handler(request: httpx.Request) -> httpx.Response:
            path = request.url.path
            if path == "/oauth2/v2.0/token":
                self.calls["token"] += 1
                body = parse_qs(request.content.decode("utf-8"))
                if body.get("grant_type") == ["refresh_token"]:
                    self.calls["refresh"] += 1
                    return httpx.Response(200, json=default_token_response("refreshed-access", "refreshed-refresh"))
                return httpx.Response(200, json=default_token_response())
            if path == "/v1.0/me":
                return httpx.Response(200, json={"id": "aad-123", "mail": "owner@contoso.com"})
            if path == "/v1.0/me/calendarView":
                self.calls["calendar"] += 1
                return httpx.Response(200, json={"value": self.events})
            if path == "/v1.0/me/onlineMeetings":
                if "zoom" in str(request.url):
                    return httpx.Response(200, json={"value": []})
                return httpx.Response(200, json={"value": [{"id": "online-evt-teams"}]})
            return httpx.Response(404, json={"error": {"code": "NotFound"}})

        self.harness = Phase4Harness(handler)
        self.client = self.harness.client
        self.headers = self.harness.headers()

    def tearDown(self) -> None:
        self.harness.close()

    def _start_oauth(self) -> str:
        res = self.client.get("/api/v1/connections/microsoft/auth-url", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        url = res.json()["authorization_url"]
        params = parse_qs(urlparse(url).query)
        return params["state"][0]

    def _complete_oauth(self, state: str) -> httpx.Response:
        return self.client.get(
            "/api/v1/connections/microsoft/callback",
            params={"code": "auth-code", "state": state},
            follow_redirects=False,
        )

    def test_auth_url_uses_pkce_and_least_privilege_scopes(self) -> None:
        res = self.client.get("/api/v1/connections/microsoft/auth-url", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        params = parse_qs(urlparse(res.json()["authorization_url"]).query)
        self.assertEqual(params["response_type"], ["code"])
        self.assertEqual(params["code_challenge_method"], ["S256"])
        self.assertIn("Calendars.Read", params["scope"][0].split())
        self.assertNotIn("Calendars.ReadWrite", params["scope"][0].split())
        self.assertNotIn("Mail.Send", params["scope"][0].split())
        with self.harness.factory() as db:
            self.assertEqual(len(db.execute(select(OAuthState)).scalars().all()), 1)

    def test_callback_single_use_and_encrypted_token_storage(self) -> None:
        state = self._start_oauth()
        res = self._complete_oauth(state)
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res.headers["location"], "http://localhost:8000/ui/connection?connected=1")

        with self.harness.factory() as db:
            connection = db.execute(select(MicrosoftConnection)).scalar_one()
            self.assertEqual(connection.email, "owner@contoso.com")
            self.assertEqual(connection.aad_user_id, "aad-123")
            self.assertEqual(connection.status, "active")
            self.assertNotIn("access-secret", connection.access_token_enc)
            self.assertNotIn("refresh-secret", connection.refresh_token_enc)
            self.assertIsNotNone(db.execute(select(AuditEvent).where(AuditEvent.action == "oauth_connected")).scalar_one_or_none())

        status = self.client.get("/api/v1/connections/microsoft/status", headers=self.headers)
        self.assertEqual(status.status_code, 200)
        self.assertTrue(status.json()["connected"])
        self.assertEqual(status.json()["missing_scopes"], [])
        self.assertNotIn("access-secret", status.text)
        self.assertEqual(status.json()["tenant_policy_preflight"], "Not tested")

        second = self._complete_oauth(state)
        self.assertEqual(second.status_code, 400)
        self.assertEqual(second.json()["error"]["code"], "INVALID_STATE")

    def test_calendar_sync_deduplication_and_categories(self) -> None:
        self._complete_oauth(self._start_oauth())
        first = self.client.post("/api/v1/connections/microsoft/sync", headers=self.headers)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json(), {"created": 3, "updated": 0, "ignored": 0, "total": 3})

        meetings = self.client.get("/api/v1/meetings", headers=self.headers).json()
        by_event = {row["calendar_event_id"]: row for row in meetings}
        self.assertEqual(by_event["evt-teams"]["status"], "DISCOVERED")
        self.assertEqual(by_event["evt-zoom"]["status"], "NOT_ELIGIBLE")
        self.assertEqual(by_event["evt-zoom"]["blocked_code"], "NO_TEAMS_URL")
        self.assertEqual(by_event["evt-cancelled"]["status"], "IGNORED")
        self.assertEqual(by_event["evt-cancelled"]["blocked_code"], "CANCELLED")

        with self.harness.factory() as db:
            self.assertGreaterEqual(len(db.execute(select(MeetingParticipant)).scalars().all()), 2)

        second = self.client.post("/api/v1/connections/microsoft/sync", headers=self.headers)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["created"], 0)
        self.assertEqual(len(self.client.get("/api/v1/meetings", headers=self.headers).json()), 3)

    def test_expired_access_token_triggers_refresh(self) -> None:
        self._complete_oauth(self._start_oauth())
        with self.harness.factory() as db:
            connection = db.execute(select(MicrosoftConnection)).scalar_one()
            connection.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
            db.commit()

        res = self.client.post("/api/v1/connections/microsoft/sync", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.calls["refresh"], 1)
        with self.harness.factory() as db:
            connection = db.execute(select(MicrosoftConnection)).scalar_one()
            self.assertEqual(connection.status, "active")
            self.assertNotIn("refreshed-access", connection.access_token_enc)

    def test_disconnect_clears_tokens_and_cancels_pending_jobs(self) -> None:
        self._complete_oauth(self._start_oauth())
        self.client.post("/api/v1/connections/microsoft/sync", headers=self.headers)
        res = self.client.post("/api/v1/connections/microsoft/disconnect", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"status": "revoked"})

        status = self.client.get("/api/v1/connections/microsoft/status", headers=self.headers).json()
        self.assertFalse(status["connected"])
        with self.harness.factory() as db:
            connection = db.execute(select(MicrosoftConnection)).scalar_one()
            self.assertEqual(connection.status, "revoked")
            self.assertEqual(connection.access_token_enc, "")
            self.assertEqual(connection.refresh_token_enc, "")
            meeting = db.execute(select(Meeting).where(Meeting.calendar_event_id == "evt-teams")).scalar_one()
            self.assertEqual(meeting.status, "IGNORED")
            self.assertEqual(meeting.blocked_code, "DISCONNECTED")

    def test_ui_and_authorization_boundaries(self) -> None:
        ui = self.client.get("/ui/connection")
        self.assertEqual(ui.status_code, 200)
        self.assertIn("Least-privilege", ui.text)
        self.assertEqual(self.client.get("/api/v1/connections/microsoft/status").status_code, 401)
        self.assertEqual(
            self.client.get("/api/v1/connections/microsoft/status", headers={"Authorization": "Bearer bad"}).status_code,
            401,
        )
        redirect = self.client.get(
            "/api/v1/connections/microsoft/callback",
            params={"error": "access_denied"},
            follow_redirects=False,
        )
        self.assertEqual(redirect.status_code, 302)
        self.assertIn("error=access_denied", redirect.headers["location"])

    def test_admin_can_view_all_users_meetings(self) -> None:
        self._complete_oauth(self._start_oauth())
        self.client.post("/api/v1/connections/microsoft/sync", headers=self.headers)
        other_user = self.client.get("/api/v1/meetings", headers=self.harness.headers(crm_user_id=2)).json()
        self.assertEqual(other_user, [])
        admin = self.client.get("/api/v1/meetings", headers=self.harness.headers(crm_user_id=9, is_admin=True)).json()
        self.assertEqual(len(admin), 3)


class OAuthConsentErrorTests(unittest.TestCase):
    def test_invalid_grant_maps_to_consent_error(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(400, json={"error": "invalid_grant", "error_description": "expired"})

        harness = Phase4Harness(handler)
        try:
            res = harness.client.get("/api/v1/connections/microsoft/auth-url", headers=harness.headers())
            state = parse_qs(urlparse(res.json()["authorization_url"]).query)["state"][0]
            callback = harness.client.get(
                "/api/v1/connections/microsoft/callback",
                params={"code": "bad-code", "state": state},
            )
            self.assertEqual(callback.status_code, 401)
            self.assertEqual(callback.json()["error"]["code"], "CONSENT_ERROR")
            self.assertNotIn("expired", callback.text)
        finally:
            harness.close()


if __name__ == "__main__":
    unittest.main()
