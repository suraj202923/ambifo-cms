import re

METRIC_KEYS = (
    "meetings_total",
    "transcripts_total",
    "summaries_total",
    "sync_queue_pending",
    "sync_queue_failed",
    "audit_events_total",
    "capture_blocked_recent",
    "capture_failed_recent",
)


def _escape_label(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", value)


def render_prometheus_metrics(metrics: dict) -> str:
    environment = _escape_label(str(metrics.get("environment", "unknown")))
    lines = ["# TYPE assistone_info gauge", f'assistone_info{{environment="{environment}"}} 1']
    for key in METRIC_KEYS:
        name = f"assistone_{key}"
        lines.append(f"# TYPE {name} gauge")
        lines.append(f"{name} {int(metrics.get(key, 0))}")
    lines.append("# TYPE assistone_meetings_by_status gauge")
    by_status = metrics.get("meetings_by_status") or {}
    for status, count in sorted(by_status.items()):
        label = _escape_label(str(status))
        lines.append(f'assistone_meetings_by_status{{status="{label}"}} {int(count)}')
    return "\n".join(lines) + "\n"
