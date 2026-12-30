import re
from dataclasses import dataclass, field
from typing import Protocol

from ..config import Settings
from ..errors import AssistOneError
from .graph_transcripts import (
    ATTRIBUTED_FORMAT,
    UNATTRIBUTED_FORMAT,
    ParsedSegment,
    parse_transcript_segments,
)

APPROVED_TRANSCRIPTION_PROVIDER = "microsoft-teams-graph"
LANGUAGE_RE = re.compile(r"^(?:und|[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*)$")


@dataclass(frozen=True)
class NormalizedTranscript:
    provider_ref: str
    content_format: str
    language: str
    segments: list[ParsedSegment]
    warnings: list[str] = field(default_factory=list)


class TranscriptProvider(Protocol):
    provider_ref: str

    def supports_content_format(self, content_format: str) -> bool: ...

    def normalize(self, content: str, content_format: str) -> NormalizedTranscript: ...


class MicrosoftTeamsGraphProvider:
    provider_ref = APPROVED_TRANSCRIPTION_PROVIDER

    def supports_content_format(self, content_format: str) -> bool:
        return content_format in {ATTRIBUTED_FORMAT, UNATTRIBUTED_FORMAT}

    def normalize(self, content: str, content_format: str) -> NormalizedTranscript:
        if not self.supports_content_format(content_format):
            raise AssistOneError("INVALID_INPUT", "Unsupported transcript content format", 400)
        segments, warnings = parse_transcript_segments(content, content_format)
        return NormalizedTranscript(
            provider_ref=self.provider_ref,
            content_format=content_format,
            language="und",
            segments=segments,
            warnings=warnings,
        )


APPROVED_PROVIDERS: dict[str, TranscriptProvider] = {
    APPROVED_TRANSCRIPTION_PROVIDER: MicrosoftTeamsGraphProvider(),
}


def get_transcript_provider(provider_ref: str | None = None, settings: Settings | None = None) -> TranscriptProvider:
    selected = provider_ref
    if selected is None and settings is not None:
        selected = settings.llm_provider
    if selected is None:
        selected = APPROVED_TRANSCRIPTION_PROVIDER
    provider = APPROVED_PROVIDERS.get(selected)
    if provider is None:
        raise AssistOneError(
            "PROVIDER_NOT_APPROVED",
            "Transcription provider has not been approved; only Microsoft Teams Graph transcripts are supported",
            403,
        )
    return provider


def normalize_transcript(
    content: str,
    content_format: str,
    provider_ref: str | None = None,
    settings: Settings | None = None,
) -> NormalizedTranscript:
    provider = get_transcript_provider(provider_ref, settings)
    return provider.normalize(content, content_format)


def validate_language(language: str) -> str:
    normalized = language.strip()
    if not LANGUAGE_RE.match(normalized):
        raise AssistOneError("INVALID_INPUT", "Invalid transcript language tag", 400)
    return normalized
