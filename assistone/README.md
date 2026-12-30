# AssistOne — foundation, OAuth/calendar, and transcript review

Independently authored service foundation for AssistOne. Isolated from Ambifo CRM (`backend/`, `frontend/`, `engine/`); no CRM files or production resources are modified here.

## Layout

- `app/config.py` — environment validation, least-privilege Graph scope allowlist, non-local secret/DB gates.
- `app/database.py` — SQLAlchemy engine/session factory and `get_db` dependency.
- `app/models/` — AssistOne-owned schema (12 tables from `architecture/assistone-data-model.md`).
- `app/routers/health.py` — `/health` liveness and `/ready` DB readiness.
- `app/errors.py` — uniform error contract and Microsoft Graph `innerError.code` mapping.
- `app/logging.py` — structured JSON/text logging with `trace_id` and secret redaction.
- `app/main.py` — FastAPI app factory, CORS, request trace middleware.
- `app/routers/connections.py` — Microsoft OAuth, calendar sync, and standalone connection UI.
- `app/routers/meetings.py` — meeting list/detail, consent acknowledgement, capture, retry, and transcript endpoints.
- `app/services/graph_calendar.py` — calendar parsing, Teams URL normalization, live-event exclusion.
- `app/services/graph_transcripts.py` — Graph `onlineMeeting`, transcript list/content retrieval, WebVTT parsing.
- `app/services/capture.py` — consent-gated post-meeting capture state machine, backoff, dedupe, worker tick.
- `app/services/transcription.py` — approved provider registry and source-only transcript normalization.
- `app/services/transcript_review.py` — human review/correction with source preservation and sanitized audits.
- `migrations/versions/0002_transcript_review.py` — language, provider, and review/correction fields.
- `app/worker/main.py` — worker loop running capture ticks.
- `migrations/` — Alembic environment and `0001_initial` revision.
- `scripts/license_scan.py`, `scripts/secret_scan.py` — CI license and secret checks.

## Run locally (SQLite, no Docker required)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r requirements-dev.txt
Copy-Item .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
python -m app.worker.main
```

Default `.env.example` uses SQLite for local development. Staging and production require PostgreSQL plus a high-entropy `ASSISTONE_SERVICE_SIGNING_KEY`; weak defaults and forbidden Graph scopes (`Calendars.ReadWrite`, `Mail.Send`) are rejected at startup.

## Run with Docker Compose (PostgreSQL)

```powershell
$env:ASSISTONE_DB_PASSWORD = "choose-a-strong-password"
docker compose up --build
```

Compose runs `alembic upgrade head` before starting `api`, and starts `worker` alongside it. Database port is not published.

## Tests and checks

```powershell
python -m unittest discover -s tests -t . -v
ruff check .
python scripts/license_scan.py
python scripts/secret_scan.py
```

Tests cover configuration validation, health/readiness, error contract and Graph error mapping, structured logging redaction, all 12 schema entities and unique constraints, Alembic upgrade/downgrade, OAuth/calendar sync, Graph transcript retrieval, consent-gated capture, approved-provider normalization, human review/correction, API authorization, and the license/secret scanners.

## Status and gate

Docker/PostgreSQL are not installed in the local environment, so Compose startup is `Not tested` here; SQLite unit, schema, migration, OAuth/calendar, and capture tests pass locally. Live non-production Microsoft 365 tenant validation remains `Not tested`. Ambifo CRM files outside `assistone/` and `.github/workflows/ci.yml` are untouched.
