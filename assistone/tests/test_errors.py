import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.errors import AssistOneError, from_graph_error, register_exception_handlers
from app.logging import bind_trace_id, reset_trace_id


class ErrorContractTests(unittest.TestCase):
    def test_graph_error_mapping(self) -> None:
        blocked = from_graph_error("GraphAccessToTranscriptsDisabled")
        self.assertEqual(blocked.code, "CAPTURE_BLOCKED")
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.inner_code, "GraphAccessToTranscriptsDisabled")

        attributed = from_graph_error("SpeakerAttributionNotAllowed")
        self.assertEqual(attributed.code, "SPEAKER_ATTRIBUTION_DENIED")

        consent = from_graph_error("invalid_grant")
        self.assertEqual(consent.code, "CONSENT_ERROR")

        unknown = from_graph_error("SomethingElse")
        self.assertEqual(unknown.code, "UPSTREAM_ERROR")
        self.assertEqual(unknown.status_code, 502)

    def test_error_response_shape_and_trace_id(self) -> None:
        app = FastAPI()
        register_exception_handlers(app)

        @app.get("/boom")
        def boom() -> None:
            raise AssistOneError("CAPTURE_BLOCKED", "Blocked by tenant policy", 403, "GraphAccessToTranscriptsDisabled")

        @app.get("/bad")
        def bad() -> None:
            raise AssistOneError("BAD", "Bad request", 400)

        token = bind_trace_id("trace-abc")
        try:
            with TestClient(app) as client:
                res = client.get("/boom")
                self.assertEqual(res.status_code, 403)
                body = res.json()["error"]
                self.assertEqual(body["code"], "CAPTURE_BLOCKED")
                self.assertEqual(body["inner_code"], "GraphAccessToTranscriptsDisabled")
                self.assertEqual(body["trace_id"], "trace-abc")
                self.assertEqual(res.headers["X-Trace-Id"], "trace-abc")

                not_found = client.get("/missing")
                self.assertEqual(not_found.status_code, 404)
                self.assertEqual(not_found.json()["error"]["code"], "NOT_FOUND")
        finally:
            reset_trace_id(token)


if __name__ == "__main__":
    unittest.main()
