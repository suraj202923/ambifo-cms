import json
import unittest
from pathlib import Path

from app.services.monitoring import METRIC_KEYS
from scripts import validate_staging_template

ROOT = Path(__file__).resolve().parents[1]


class StagingTemplateTests(unittest.TestCase):
    def test_cloudformation_template_passes_validation(self):
        errors = validate_staging_template.validate_template(ROOT / "deploy" / "staging-cloudformation.json")
        self.assertEqual(errors, [])

    def test_staging_template_contains_no_hardcoded_secret_defaults(self):
        raw = (ROOT / "deploy" / "staging-cloudformation.json").read_text(encoding="utf-8")
        self.assertNotIn("replace-with-at-least-32-random-bytes", raw)
        self.assertNotIn("StrongPassword123", raw)
        template = json.loads(raw)
        for name in validate_staging_template.SECRET_PARAMS:
            self.assertNotIn("Default", template["Parameters"][name])

    def test_alarm_metrics_match_exposed_prometheus_keys(self):
        alarms = json.loads((ROOT / "deploy" / "cloudwatch-alarms.json").read_text(encoding="utf-8"))
        custom_metrics = {
            alarm["MetricName"]
            for alarm in alarms
            if alarm["Namespace"] == "AssistOne"
        }
        exposed = {f"assistone_{key}" for key in METRIC_KEYS}
        self.assertTrue(custom_metrics)
        self.assertTrue(custom_metrics.issubset(exposed))


if __name__ == "__main__":
    unittest.main()
