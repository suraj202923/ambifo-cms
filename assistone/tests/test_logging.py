import json
import logging
import unittest

from app.logging import (
    StructuredFormatter,
    bind_trace_id,
    log_event,
    reset_trace_id,
    sanitize_fields,
)


class LoggingTests(unittest.TestCase):
    def test_json_formatter_includes_trace_id_and_excludes_secrets(self) -> None:
        token = bind_trace_id("trace-123")
        try:
            formatter = StructuredFormatter(json_output=True)
            record = logging.LogRecord(
                name="assistone.test",
                level=logging.INFO,
                pathname=__file__,
                lineno=1,
                msg="connection stored",
                args=(),
                exc_info=None,
            )
            record.extra_fields = {
                "access_token": "secret-value",
                "client_secret": "another-secret",
                "tenant_id": "tenant-1",
            }
            payload = json.loads(formatter.format(record))
            self.assertEqual(payload["trace_id"], "trace-123")
            self.assertEqual(payload["tenant_id"], "tenant-1")
            self.assertNotIn("access_token", payload)
            self.assertNotIn("client_secret", payload)
            self.assertNotIn("secret-value", json.dumps(payload))
        finally:
            reset_trace_id(token)

    def test_sanitize_fields_handles_nested_structures(self) -> None:
        cleaned = sanitize_fields(
            {
                "refresh_token_enc": "abc",
                "nested": {"password": "xyz", "status": "ok"},
                "items": [{"authorization": "Bearer x", "id": 1}],
            }
        )
        self.assertEqual(cleaned, {"nested": {"status": "ok"}, "items": [{"id": 1}]})

    def test_log_event_does_not_raise(self) -> None:
        logger = logging.getLogger("assistone.test.event")
        log_event(logger, logging.INFO, "worker_tick", processed=0)


if __name__ == "__main__":
    unittest.main()
