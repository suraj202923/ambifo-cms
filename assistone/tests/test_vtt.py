import unittest

from app.services.graph_transcripts import (
    ATTRIBUTED_FORMAT,
    UNATTRIBUTED_FORMAT,
    content_sha256,
    parse_transcript_content,
)

from .phase5_helpers import ATTRIBUTED_VTT, UNATTRIBUTED_TEXT


class VttParserTests(unittest.TestCase):
    def test_attributed_vtt_preserves_timestamps_and_speakers(self) -> None:
        segments = parse_transcript_content(ATTRIBUTED_VTT, ATTRIBUTED_FORMAT)
        self.assertEqual(len(segments), 2)
        self.assertEqual(segments[0].start_ms, 1000)
        self.assertEqual(segments[0].end_ms, 4000)
        self.assertEqual(segments[0].speaker_label, "Alice Smith")
        self.assertEqual(segments[0].speaker_confidence, "source")
        self.assertIn("renewal", segments[0].text)
        self.assertEqual(segments[1].start_ms, 4500)
        self.assertEqual(segments[1].end_ms, 7250)
        self.assertEqual(segments[1].speaker_label, "Bob Jones")

    def test_negative_offsets_and_malformed_cues_do_not_crash(self) -> None:
        content = """WEBVTT

-00:00:01.000 --> 00:00:02.000
<v Alice>Negative offset line.

not a timestamp --> also bad
<c>Plain tagged line</c>

00:00:03.000 --> 00:00:04.000
<v>Bad voice tag</v>
"""
        segments = parse_transcript_content(content, ATTRIBUTED_FORMAT)
        self.assertEqual(len(segments), 3)
        self.assertIsNone(segments[0].start_ms)
        self.assertEqual(segments[0].end_ms, 2000)
        self.assertEqual(segments[0].speaker_label, "Alice")
        self.assertIsNone(segments[1].start_ms)
        self.assertEqual(segments[1].speaker_label, "Unknown")
        self.assertEqual(segments[1].speaker_confidence, "unknown")
        self.assertEqual(segments[1].text, "Plain tagged line")
        self.assertEqual(segments[2].speaker_label, "Unknown")
        self.assertEqual(segments[2].speaker_confidence, "unknown")

    def test_unattributed_fallback_marks_all_speakers_unknown(self) -> None:
        segments = parse_transcript_content(UNATTRIBUTED_TEXT, UNATTRIBUTED_FORMAT)
        self.assertEqual(len(segments), 2)
        for segment in segments:
            self.assertIsNone(segment.start_ms)
            self.assertIsNone(segment.end_ms)
            self.assertEqual(segment.speaker_label, "Unknown")
            self.assertEqual(segment.speaker_confidence, "unknown")

    def test_content_hash_is_stable(self) -> None:
        self.assertEqual(content_sha256(ATTRIBUTED_VTT), content_sha256(ATTRIBUTED_VTT))
        self.assertNotEqual(content_sha256(ATTRIBUTED_VTT), content_sha256(UNATTRIBUTED_TEXT))


if __name__ == "__main__":
    unittest.main()
