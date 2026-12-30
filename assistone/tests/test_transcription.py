import unittest

import httpx
from sqlalchemy import select

from app.errors import AssistOneError
from app.models import AuditEvent
from app.services.transcription import (
    APPROVED_TRANSCRIPTION_PROVIDER,
    get_transcript_provider,
    normalize_transcript,
    validate_language,
)
from tests.helpers import make_settings

from .phase5_helpers import ATTRIBUTED_VTT, make_capture_harness, seed_capture_meeting

MALFORMED_VTT = """WEBVTT

-00:00:01.000 --> 00:00:02.000
<v Alice>Negative offset line.

not a timestamp --> also bad
<c>Plain tagged line</c>

00:00:03.000 --> 00:00:04.000
<v>Bad voice tag</v>
"""


class TranscriptionProviderTests(unittest.TestCase):
    def test_only_approved_provider_is_available(self) -> None:
        provider = get_transcript_provider()
        self.assertEqual(provider.provider_ref, APPROVED_TRANSCRIPTION_PROVIDER)
        with self.assertRaises(AssistOneError) as ctx:
            get_transcript_provider("unapproved-stt")
        self.assertEqual(ctx.exception.code, "PROVIDER_NOT_APPROVED")
        settings = make_settings(llm_provider="unapproved-llm")
        with self.assertRaises(AssistOneError):
            get_transcript_provider(settings=settings)

    def test_tc10_negative_offsets_and_malformed_cues_log_sanitized_warnings(self) -> None:
        with self.assertLogs("assistone.graph.transcripts", level="WARNING") as captured:
            normalized = normalize_transcript(MALFORMED_VTT, "text/vtt")
        self.assertEqual(normalized.provider_ref, APPROVED_TRANSCRIPTION_PROVIDER)
        self.assertEqual(normalized.language, "und")
        self.assertEqual(len(normalized.segments), 3)
        self.assertIsNone(normalized.segments[0].start_ms)
        self.assertEqual(normalized.segments[0].end_ms, 2000)
        self.assertEqual(normalized.segments[0].speaker_confidence, "source")
        self.assertEqual(normalized.segments[1].speaker_confidence, "unknown")
        self.assertEqual(normalized.segments[2].speaker_confidence, "unknown")
        self.assertIn("negative_timestamp", normalized.warnings)
        self.assertIn("malformed_cue", normalized.warnings)
        self.assertIn("malformed_voice_tag", normalized.warnings)
        combined = "\n".join(
            record.getMessage() + "\n" + str(getattr(record, "extra_fields", {}))
            for record in captured.records
        )
        for forbidden in ("Negative offset line", "Plain tagged line", "Bad voice tag", "not a timestamp"):
            self.assertNotIn(forbidden, combined)

    def test_language_tag_validation(self) -> None:
        self.assertEqual(validate_language("en-US"), "en-US")
        self.assertEqual(validate_language("und"), "und")
        for value in ("", "english", "en-US;drop", "x" * 40):
            with self.assertRaises(AssistOneError):
                validate_language(value)

    def test_unsupported_content_format_rejected(self) -> None:
        with self.assertRaises(AssistOneError) as ctx:
            normalize_transcript("hello", "audio/wav")
        self.assertEqual(ctx.exception.code, "INVALID_INPUT")


class Phase6TranscriptReviewTests(unittest.TestCase):
    def _make_harness(self, content: str = ATTRIBUTED_VTT):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/v1.0/me/onlineMeetings/online-1/transcripts":
                return httpx.Response(200, json={"value": [{"id": "tr-review"}]})
            if request.url.path == "/v1.0/me/onlineMeetings/online-1/transcripts/tr-review/content":
                return httpx.Response(200, text=content)
            return httpx.Response(404)

        return make_capture_harness(handler)

    def _seed_reviewable_meeting(self, harness) -> str:
        meeting_id = seed_capture_meeting(harness)
        captured = harness.client.post(
            f"/api/v1/meetings/{meeting_id}/capture",
            headers=harness.headers(),
        )
        self.assertEqual(captured.status_code, 200)
        self.assertEqual(captured.json()["outcome"], "ready")
        return str(meeting_id)

    def test_review_and_correction_preserves_source_and_audits_without_text(self) -> None:
        harness = self._make_harness()
        try:
            meeting_id = self._seed_reviewable_meeting(harness)
            owner = harness.headers()
            before = harness.client.get(f"/api/v1/meetings/{meeting_id}/transcript", headers=owner).json()
            self.assertEqual(before["language"], "und")
            self.assertEqual(before["provider_ref"], APPROVED_TRANSCRIPTION_PROVIDER)
            self.assertEqual(before["review_status"], "pending")
            self.assertFalse(before["segments"][0]["is_edited"])

            reviewed = harness.client.patch(
                f"/api/v1/meetings/{meeting_id}/transcript/review",
                json={
                    "language": "en-US",
                    "segments": [
                        {
                            "seq": 1,
                            "speaker_label": "Alice Corrected",
                            "text": "Corrected renewal text.",
                            "start_ms": 1500,
                        }
                    ],
                },
                headers=owner,
            )
            self.assertEqual(reviewed.status_code, 200)
            self.assertEqual(reviewed.json()["corrected_seqs"], [1])
            self.assertEqual(reviewed.json()["language"], "en-US")
            self.assertEqual(reviewed.json()["review_status"], "reviewed")

            after = harness.client.get(f"/api/v1/meetings/{meeting_id}/transcript", headers=owner).json()
            segment = after["segments"][0]
            self.assertEqual(segment["speaker_label"], "Alice Corrected")
            self.assertEqual(segment["text"], "Corrected renewal text.")
            self.assertEqual(segment["start_ms"], 1500)
            self.assertEqual(segment["end_ms"], 4000)
            self.assertEqual(segment["speaker_confidence"], "human")
            self.assertTrue(segment["is_edited"])
            self.assertEqual(segment["original_speaker_label"], "Alice Smith")
            self.assertIn("renewal", segment["original_text"])

            with harness.factory() as db:
                events = db.execute(
                    select(AuditEvent).where(AuditEvent.action == "transcript_reviewed")
                ).scalars().all()
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0].metadata_json["corrected_seqs"], [1])
            self.assertNotIn("Corrected renewal text.", str(events[0].metadata_json))

            second = harness.client.patch(
                f"/api/v1/meetings/{meeting_id}/transcript/review",
                json={"segments": [{"seq": 1, "speaker_label": "Alice Final"}]},
                headers=owner,
            )
            self.assertEqual(second.status_code, 200)
            final = harness.client.get(f"/api/v1/meetings/{meeting_id}/transcript", headers=owner).json()
            self.assertEqual(final["segments"][0]["speaker_label"], "Alice Final")
            self.assertEqual(final["segments"][0]["original_speaker_label"], "Alice Smith")
            self.assertEqual(final["segments"][0]["text"], "Corrected renewal text.")
        finally:
            harness.close()

    def test_review_validation_and_access_control(self) -> None:
        harness = self._make_harness()
        try:
            meeting_id = self._seed_reviewable_meeting(harness)
            url = f"/api/v1/meetings/{meeting_id}/transcript/review"
            outsider = harness.headers(crm_user_id=99)
            forbidden = harness.client.patch(url, json={"segments": []}, headers=outsider)
            self.assertEqual(forbidden.status_code, 403)

            for payload in (
                {"segments": [{"seq": 999, "text": "nope"}]},
                {"language": "bad tag"},
                {"segments": [{"seq": 1, "start_ms": 5000}]},
                {"segments": [{"seq": 1, "speaker_label": "   "}]},
            ):
                response = harness.client.patch(url, json=payload, headers=harness.headers())
                self.assertEqual(response.status_code, 400, payload)
                self.assertEqual(response.json()["error"]["code"], "INVALID_INPUT")
            unchanged = harness.client.get(
                f"/api/v1/meetings/{meeting_id}/transcript", headers=harness.headers()
            ).json()
            self.assertEqual(unchanged["segments"][0]["speaker_label"], "Alice Smith")
            self.assertEqual(unchanged["review_status"], "pending")

            admin = harness.headers(crm_user_id=99, is_admin=True)
            allowed = harness.client.patch(url, json={"segments": []}, headers=admin)
            self.assertEqual(allowed.status_code, 200)
            self.assertEqual(allowed.json()["corrected_seqs"], [])
        finally:
            harness.close()

    def test_tc10_malformed_vtt_capture_records_warning_count(self) -> None:
        harness = self._make_harness(MALFORMED_VTT)
        try:
            meeting_id = self._seed_reviewable_meeting(harness)
            with harness.factory() as db:
                events = db.execute(
                    select(AuditEvent).where(AuditEvent.action == "transcript_fetched")
                ).scalars().all()
            self.assertEqual(len(events), 1)
            self.assertGreaterEqual(events[0].metadata_json["warning_count"], 3)
            self.assertEqual(events[0].metadata_json["provider_ref"], APPROVED_TRANSCRIPTION_PROVIDER)
            transcript = harness.client.get(
                f"/api/v1/meetings/{meeting_id}/transcript", headers=harness.headers()
            ).json()
            self.assertEqual(len(transcript["segments"]), 3)
            self.assertIsNone(transcript["segments"][0]["start_ms"])
        finally:
            harness.close()
