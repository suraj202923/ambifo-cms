import hashlib
import html
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import quote

import httpx

from ..config import Settings
from ..errors import AssistOneError
from ..logging import get_logger, log_event
from .graph_calendar import parse_graph_datetime
from .http import extract_error_code, raise_for_graph_error, request_with_retry

logger = get_logger("assistone.graph.transcripts")

ATTRIBUTED_FORMAT = "text/vtt"
UNATTRIBUTED_FORMAT = "application/vnd.microsoft.graph.transcript+text"
TIMESTAMP_RE = re.compile(r"^(-?)(\d+):(\d{2}):(\d{2})\.(\d{3})$")
CUE_RE = re.compile(r"^\s*(\S+)\s+-->\s+(\S+)(?:\s.*)?$")
VOICE_RE = re.compile(r"^<v\s+([^>]+)>(.*)$", re.DOTALL)
TAG_RE = re.compile(r"</?[^>]+>")


@dataclass(frozen=True)
class GraphTranscriptMetadata:
    graph_transcript_id: str
    call_id: str | None
    content_correlation_id: str | None
    created_date_time: datetime | None
    end_date_time: datetime | None


@dataclass(frozen=True)
class TranscriptContent:
    content: str
    content_format: str
    speaker_attributed: bool


@dataclass(frozen=True)
class ParsedSegment:
    start_ms: int | None
    end_ms: int | None
    speaker_label: str
    speaker_confidence: str
    text: str


def content_sha256(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _timestamp_to_ms(raw: str) -> int | None:
    match = TIMESTAMP_RE.match(raw.strip())
    if match is None:
        return None
    sign, hours, minutes, seconds, millis = match.groups()
    if sign == "-":
        return None
    return ((int(hours) * 3600 + int(minutes) * 60 + int(seconds)) * 1000) + int(millis)


def _clean_text(raw: str) -> str:
    return html.unescape(TAG_RE.sub("", raw)).strip()


def parse_transcript_segments(content: str, content_format: str) -> tuple[list[ParsedSegment], list[str]]:
    digest = content_sha256(content)
    warnings: list[str] = []
    if content_format != ATTRIBUTED_FORMAT:
        segments: list[ParsedSegment] = []
        for line in content.splitlines():
            text = _clean_text(line)
            if text and text.upper() != "WEBVTT":
                segments.append(ParsedSegment(None, None, "Unknown", "unknown", text))
        return segments, warnings

    segments = []
    start_ms: int | None = None
    end_ms: int | None = None
    for line in content.splitlines():
        cue = CUE_RE.match(line)
        if cue is not None:
            raw_start, raw_end = cue.group(1), cue.group(2)
            start_ms = _timestamp_to_ms(raw_start)
            end_ms = _timestamp_to_ms(raw_end)
            if raw_start.startswith("-") or raw_end.startswith("-"):
                warnings.append("negative_timestamp")
                log_event(logger, 30, "transcript_parse_warning", reason="negative_timestamp", content_sha256=digest)
            elif start_ms is None or end_ms is None:
                warnings.append("malformed_cue")
                log_event(logger, 30, "transcript_parse_warning", reason="malformed_cue", content_sha256=digest)
            continue
        stripped = line.strip()
        if not stripped or stripped.upper() == "WEBVTT":
            start_ms = None
            end_ms = None
            continue
        if "-->" in stripped:
            warnings.append("malformed_cue")
            log_event(logger, 30, "transcript_parse_warning", reason="malformed_cue", content_sha256=digest)
            start_ms = None
            end_ms = None
            continue
        voice = VOICE_RE.match(stripped)
        if voice is not None:
            speaker_label = _clean_text(voice.group(1)) or "Unknown"
            text = _clean_text(voice.group(2))
            confidence = "source" if speaker_label != "Unknown" else "unknown"
        else:
            speaker_label = "Unknown"
            confidence = "unknown"
            text = _clean_text(stripped)
            if "<v" in stripped:
                warnings.append("malformed_voice_tag")
                log_event(logger, 30, "transcript_parse_warning", reason="malformed_voice_tag", content_sha256=digest)
        if text:
            segments.append(ParsedSegment(start_ms, end_ms, speaker_label, confidence, text))
        start_ms = None
        end_ms = None
    return segments, warnings


def parse_transcript_content(content: str, content_format: str) -> list[ParsedSegment]:
    segments, _ = parse_transcript_segments(content, content_format)
    return segments


async def resolve_online_meeting(
    settings: Settings,
    join_web_url: str,
    access_token: str,
    client: httpx.AsyncClient,
) -> str | None:
    escaped = join_web_url.replace("'", "''")
    response = await request_with_retry(
        client,
        "GET",
        f"{settings.graph_base_url.rstrip('/')}/me/onlineMeetings",
        settings,
        token=access_token,
        params={"$filter": f"JoinWebUrl eq '{escaped}'", "$select": "id,joinWebUrl"},
    )
    if response.status_code == 401:
        raise AssistOneError("CONSENT_ERROR", "Microsoft access token was rejected", 401)
    raise_for_graph_error(response)
    try:
        payload: Any = response.json()
    except ValueError as exc:
        raise AssistOneError("UPSTREAM_ERROR", "Invalid onlineMeeting response from Graph", 502) from exc
    values = payload.get("value") if isinstance(payload, dict) else None
    if not isinstance(values, list):
        return None
    for item in values:
        if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]:
            return item["id"]
    return None


async def list_transcripts(
    settings: Settings,
    online_meeting_id: str,
    access_token: str,
    client: httpx.AsyncClient,
) -> list[GraphTranscriptMetadata]:
    encoded_id = quote(online_meeting_id, safe="")
    response = await request_with_retry(
        client,
        "GET",
        f"{settings.graph_base_url.rstrip('/')}/me/onlineMeetings/{encoded_id}/transcripts",
        settings,
        token=access_token,
        params={
            "$select": "id,callId,contentCorrelationId,createdDateTime,endDateTime",
            "$top": "50",
        },
    )
    if response.status_code == 401:
        raise AssistOneError("CONSENT_ERROR", "Microsoft access token was rejected", 401)
    raise_for_graph_error(response)
    try:
        payload: Any = response.json()
    except ValueError as exc:
        raise AssistOneError("UPSTREAM_ERROR", "Invalid transcript list response from Graph", 502) from exc
    values = payload.get("value") if isinstance(payload, dict) else None
    if not isinstance(values, list):
        return []
    results: list[GraphTranscriptMetadata] = []
    for item in values:
        if not isinstance(item, dict):
            continue
        transcript_id = item.get("id")
        if not isinstance(transcript_id, str) or not transcript_id:
            continue
        call_id = item.get("callId") if isinstance(item.get("callId"), str) else None
        correlation_id = (
            item.get("contentCorrelationId") if isinstance(item.get("contentCorrelationId"), str) else None
        )
        results.append(
            GraphTranscriptMetadata(
                graph_transcript_id=transcript_id,
                call_id=call_id,
                content_correlation_id=correlation_id,
                created_date_time=parse_graph_datetime(item.get("createdDateTime")),
                end_date_time=parse_graph_datetime(item.get("endDateTime")),
            )
        )
    return results


def _content_url(settings: Settings, online_meeting_id: str, transcript_id: str) -> str:
    return (
        f"{settings.graph_base_url.rstrip('/')}/me/onlineMeetings/"
        f"{quote(online_meeting_id, safe='')}/transcripts/{quote(transcript_id, safe='')}/content"
    )


async def fetch_transcript_content(
    settings: Settings,
    online_meeting_id: str,
    transcript: GraphTranscriptMetadata,
    access_token: str,
    client: httpx.AsyncClient,
) -> TranscriptContent:
    url = _content_url(settings, online_meeting_id, transcript.graph_transcript_id)
    response = await request_with_retry(
        client,
        "GET",
        url,
        settings,
        token=access_token,
        headers={"Accept": ATTRIBUTED_FORMAT},
    )
    if response.status_code == 401:
        raise AssistOneError("CONSENT_ERROR", "Microsoft access token was rejected", 401)
    if response.status_code == 403 and extract_error_code(response) == "SpeakerAttributionNotAllowed":
        log_event(logger, 20, "transcript_unattributed_fallback", graph_transcript_id=transcript.graph_transcript_id[:64])
        fallback = await request_with_retry(
            client,
            "GET",
            url,
            settings,
            token=access_token,
            headers={"Accept": UNATTRIBUTED_FORMAT},
        )
        if fallback.status_code == 401:
            raise AssistOneError("CONSENT_ERROR", "Microsoft access token was rejected", 401)
        raise_for_graph_error(fallback)
        return TranscriptContent(fallback.text, UNATTRIBUTED_FORMAT, False)
    raise_for_graph_error(response)
    return TranscriptContent(response.text, ATTRIBUTED_FORMAT, True)
