import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from ..config import Settings
from ..errors import AssistOneError
from ..logging import get_logger, log_event
from .http import raise_for_graph_error, request_with_retry

logger = get_logger("assistone.graph.calendar")

WINDOWS_TIMEZONES = {
    "UTC": "UTC",
    "Coordinated Universal Time": "UTC",
    "GMT Standard Time": "Europe/London",
    "GMT Summer Time": "Europe/London",
    "W. Europe Standard Time": "Europe/Berlin",
    "Central Europe Standard Time": "Europe/Budapest",
    "India Standard Time": "Asia/Kolkata",
    "Singapore Standard Time": "Asia/Singapore",
    "Pacific Standard Time": "America/Los_Angeles",
    "US Pacific Standard Time": "America/Los_Angeles",
    "Mountain Standard Time": "America/Denver",
    "Central Standard Time": "America/Chicago",
    "Eastern Standard Time": "America/New_York",
    "US Eastern Standard Time": "America/New_York",
    "AUS Eastern Standard Time": "Australia/Sydney",
    "Tokyo Standard Time": "Asia/Tokyo",
}

TEAMS_HOSTS = {"teams.microsoft.com", "teams.live.com"}
TEAMS_PATH_MARKERS = ("/l/meetup-join/", "/meet/", "/l/meet/")
OFFSET_PATTERN = re.compile(r"^[+-]\d{2}:?\d{2}$")
FRACTION_PATTERN = re.compile(r"(\.\d{6})\d+")


@dataclass(frozen=True)
class CalendarEvent:
    calendar_event_id: str
    event_series_id: str | None
    subject: str | None
    start_at: datetime
    end_at: datetime
    organizer_email: str | None
    attendee_emails: tuple[str, ...]
    join_web_url: str | None
    join_web_url_hash: str | None
    is_teams_meeting: bool
    is_cancelled: bool
    is_live_event: bool
    event_type: str


def normalize_join_url(url: str) -> str:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    path = re.sub(r"%[0-9a-fA-F]{2}", lambda match: match.group(0).upper(), parsed.path.lower().rstrip("/"))
    query = urlencode(sorted((k, v) for k, v in parse_qsl(parsed.query) if k == "p"))
    return urlunparse(("https", host, path, "", query, ""))


def join_url_hash(url: str) -> str:
    return hashlib.sha256(normalize_join_url(url).encode("utf-8")).hexdigest()


def is_teams_url(url: str | None) -> bool:
    if not url:
        return False
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = parsed.path.lower()
    return host in TEAMS_HOSTS and any(marker in path for marker in TEAMS_PATH_MARKERS)


def resolve_timezone(name: str | None) -> timezone | ZoneInfo:
    if not name:
        return timezone.utc
    mapped = WINDOWS_TIMEZONES.get(name, name)
    try:
        return ZoneInfo(mapped)
    except (ZoneInfoNotFoundError, ValueError):
        if OFFSET_PATTERN.match(name):
            sign = 1 if name[0] == "+" else -1
            digits = name[1:].replace(":", "")
            return timezone(sign * timedelta(hours=int(digits[:2]), minutes=int(digits[2:])))
        log_event(logger, 30, "unknown_graph_timezone_fallback_utc", time_zone=name[:64])
        return timezone.utc


def parse_graph_datetime(value: object) -> datetime | None:
    if not isinstance(value, dict):
        return None
    raw = value.get("dateTime")
    if not isinstance(raw, str) or not raw:
        return None
    cleaned = FRACTION_PATTERN.sub(r"\1", raw)
    try:
        parsed = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=resolve_timezone(value.get("timeZone")))
    return parsed.astimezone(timezone.utc)


def extract_join_url(event: dict[str, object]) -> str | None:
    online_meeting = event.get("onlineMeeting")
    if isinstance(online_meeting, dict):
        candidate = online_meeting.get("joinWebUrl")
        if isinstance(candidate, str) and candidate:
            return candidate
    candidate = event.get("joinWebUrl")
    if isinstance(candidate, str) and candidate:
        return candidate
    return None


def parse_calendar_event(event: dict[str, object]) -> CalendarEvent | None:
    event_id = event.get("id")
    start = parse_graph_datetime(event.get("start"))
    end = parse_graph_datetime(event.get("end"))
    if not isinstance(event_id, str) or start is None or end is None:
        return None

    event_type = str(event.get("type", "singleInstance"))
    if event_type == "seriesMaster":
        return None

    organizer = event.get("organizer")
    organizer_email: str | None = None
    if isinstance(organizer, dict):
        address = organizer.get("emailAddress")
        if isinstance(address, dict) and isinstance(address.get("address"), str):
            organizer_email = address["address"].lower()

    attendees: list[str] = []
    raw_attendees = event.get("attendees")
    if isinstance(raw_attendees, list):
        for attendee in raw_attendees:
            if not isinstance(attendee, dict):
                continue
            address = attendee.get("emailAddress")
            if isinstance(address, dict) and isinstance(address.get("address"), str):
                email = address["address"].lower()
                if email not in attendees:
                    attendees.append(email)

    join_url = extract_join_url(event)
    online_meeting = event.get("onlineMeeting")
    odata_type = str(event.get("@odata.type", ""))
    is_cancelled = bool(event.get("isCancelled")) or odata_type.endswith("cancelledEvent")
    is_live_event = bool(event.get("isLiveEvent")) or (
        isinstance(online_meeting, dict) and bool(online_meeting.get("isBroadcast"))
    )
    series_id = event.get("seriesMasterId")
    return CalendarEvent(
        calendar_event_id=event_id,
        event_series_id=series_id if isinstance(series_id, str) else None,
        subject=event.get("subject") if isinstance(event.get("subject"), str) else None,
        start_at=start,
        end_at=end,
        organizer_email=organizer_email,
        attendee_emails=tuple(attendees),
        join_web_url=join_url,
        join_web_url_hash=join_url_hash(join_url) if join_url and is_teams_url(join_url) else None,
        is_teams_meeting=is_teams_url(join_url) and not is_live_event,
        is_cancelled=is_cancelled,
        is_live_event=is_live_event,
        event_type=event_type,
    )


def _assert_graph_host(url: str, settings: Settings) -> None:
    expected = urlparse(settings.graph_base_url).hostname
    actual = urlparse(url).hostname
    if not expected or actual != expected:
        raise AssistOneError("UPSTREAM_ERROR", "Refusing to follow untrusted pagination link", 502)


async def list_calendar_events(
    settings: Settings,
    access_token: str,
    client: httpx.AsyncClient,
    now: datetime | None = None,
) -> list[CalendarEvent]:
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    start = current - timedelta(hours=settings.calendar_lookback_hours)
    end = current + timedelta(days=settings.calendar_window_days)
    params = {
        "startDateTime": start.isoformat(),
        "endDateTime": end.isoformat(),
        "$select": "id,type,seriesMasterId,subject,start,end,organizer,attendees,onlineMeeting,joinWebUrl,isCancelled,isLiveEvent,webLink",
        "$top": "100",
    }
    base_url = f"{settings.graph_base_url.rstrip('/')}/me/calendarView"
    url = base_url
    events: dict[str, CalendarEvent] = {}
    for _ in range(50):
        response = await request_with_retry(
            client,
            "GET",
            url,
            settings,
            token=access_token,
            headers={"Prefer": "outlook.timezone=\"UTC\""},
            params=params if url == base_url else None,
        )
        if response.status_code == 401:
            raise AssistOneError("CONSENT_ERROR", "Microsoft access token was rejected", 401)
        raise_for_graph_error(response)
        try:
            payload = response.json()
        except ValueError as exc:
            raise AssistOneError("UPSTREAM_ERROR", "Invalid calendar response from Graph", 502) from exc
        raw_events = payload.get("value")
        if isinstance(raw_events, list):
            for raw in raw_events:
                if isinstance(raw, dict):
                    parsed = parse_calendar_event(raw)
                    if parsed is not None:
                        events[parsed.calendar_event_id] = parsed
        next_link = payload.get("@odata.nextLink")
        if not isinstance(next_link, str) or not next_link:
            break
        _assert_graph_host(next_link, settings)
        url = next_link
    return list(events.values())
