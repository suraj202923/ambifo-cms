import asyncio
import unittest
from datetime import datetime, timezone

import httpx

from app.errors import AssistOneError
from app.services.graph_calendar import (
    extract_join_url,
    is_teams_url,
    join_url_hash,
    list_calendar_events,
    normalize_join_url,
    parse_calendar_event,
    parse_graph_datetime,
    resolve_timezone,
)

from .helpers import make_settings
from .phase4_helpers import graph_event


class GraphCalendarTests(unittest.TestCase):
    def test_timezone_resolution_and_utc_normalization(self) -> None:
        self.assertEqual(str(resolve_timezone("India Standard Time")), "Asia/Kolkata")
        parsed = parse_graph_datetime({"dateTime": "2026-12-30T14:00:00.0000000", "timeZone": "India Standard Time"})
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.hour, 8)
        self.assertEqual(parsed.tzinfo, timezone.utc)
        self.assertEqual(str(resolve_timezone("Unknown Zone")), "UTC")

    def test_teams_url_detection_and_normalization(self) -> None:
        url = "https://teams.microsoft.com/L/meetup-join/19%3Ameeting/0?p=passcode&context=%7B%22x%22%3A1%7D"
        self.assertTrue(is_teams_url(url))
        self.assertFalse(is_teams_url("https://zoom.us/j/123"))
        self.assertFalse(is_teams_url(None))
        self.assertEqual(normalize_join_url(url), "https://teams.microsoft.com/l/meetup-join/19%3Ameeting/0?p=passcode")
        variant = url.replace("https://teams.microsoft.com", "HTTPS://TEAMS.MICROSOFT.COM").replace("%3A", "%3a")
        self.assertEqual(join_url_hash(url), join_url_hash(variant))

    def test_parse_event_variants(self) -> None:
        cancelled = parse_calendar_event(graph_event("evt-c", is_cancelled=True))
        self.assertIsNotNone(cancelled)
        self.assertTrue(cancelled.is_cancelled)

        series_master = parse_calendar_event(graph_event("evt-s", event_type="seriesMaster"))
        self.assertIsNone(series_master)

        non_teams = parse_calendar_event(graph_event("evt-z", join_url="https://zoom.us/j/123"))
        self.assertIsNotNone(non_teams)
        self.assertFalse(non_teams.is_teams_meeting)
        self.assertIsNone(non_teams.join_web_url_hash)

    def test_extract_join_url_from_structured_fields(self) -> None:
        self.assertEqual(extract_join_url({"joinWebUrl": "https://teams.live.com/meet/123"}), "https://teams.live.com/meet/123")
        self.assertIsNone(extract_join_url({}))

    def test_pagination_and_retry_on_429(self) -> None:
        calls = {"count": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path != "/v1.0/me/calendarView":
                return httpx.Response(404)
            calls["count"] += 1
            if calls["count"] == 1:
                return httpx.Response(429, headers={"Retry-After": "0"})
            if "skip=1" not in str(request.url):
                return httpx.Response(
                    200,
                    json={
                        "value": [graph_event("evt-1")],
                        "@odata.nextLink": "https://graph.example.test/v1.0/me/calendarView?skip=1",
                    },
                )
            return httpx.Response(200, json={"value": [graph_event("evt-2"), graph_event("evt-1")]})

        async def run() -> list:
            settings = make_settings(
                graph_base_url="https://graph.example.test/v1.0",
                graph_max_retries=3,
                calendar_lookback_hours=48,
                calendar_window_days=14,
            )
            transport = httpx.MockTransport(handler)
            async with httpx.AsyncClient(transport=transport) as client:
                return await list_calendar_events(settings, "access", client, now=datetime(2026, 12, 30, tzinfo=timezone.utc))

        events = asyncio.run(run())
        self.assertEqual([event.calendar_event_id for event in events], ["evt-1", "evt-2"])
        self.assertEqual(calls["count"], 3)

    def test_untrusted_pagination_link_rejected(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "value": [graph_event("evt-1")],
                    "@odata.nextLink": "https://evil.example.test/me/calendarView?skip=1",
                },
            )

        async def run() -> None:
            settings = make_settings(graph_max_retries=1)
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                await list_calendar_events(settings, "access", client)

        with self.assertRaises(AssistOneError) as ctx:
            asyncio.run(run())
        self.assertEqual(ctx.exception.code, "UPSTREAM_ERROR")


if __name__ == "__main__":
    unittest.main()
