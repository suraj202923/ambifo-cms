import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models.crm import Lead

SOURCE_WEBSITE = "website"
RESUME_DIR = Path(__file__).resolve().parents[2] / "storage" / "web-leads" / "resumes"
MAX_RESUME_BYTES = 5 * 1024 * 1024
RESUME_TYPES = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
MAX_SUBMISSIONS = 100


def _normalize_email(value: str) -> str:
    return value.strip().lower()


def _load_raw_payload(value: str | None) -> dict[str, Any]:
    if value:
        try:
            parsed = json.loads(value)
            if isinstance(parsed, dict) and parsed.get("web_lead") is True:
                return parsed
        except (TypeError, ValueError):
            pass
    return {"web_lead": True, "forms": {}, "submissions": []}


def _tag_values(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip()[:60] for part in value.split(",") if part.strip()][:20]


def _merge_tags(existing: str | None, additions: list[str]) -> str:
    values = _tag_values(existing)
    for addition in additions:
        for value in _tag_values(addition):
            if value not in values:
                values.append(value)
    return ", ".join(values)[:255] or "website"


def _merge_notes(existing: str | None, latest: str | None) -> str | None:
    if not latest:
        return existing
    if not existing or latest in existing:
        return latest
    return f"{latest}\n\n--- earlier notes ---\n{existing}"


def _fill_missing(lead: Lead, values: dict[str, Any]) -> None:
    for field, value in values.items():
        if value and not getattr(lead, field, None):
            setattr(lead, field, value)


async def store_resume(file: UploadFile | None) -> dict[str, Any] | None:
    if file is None or not file.filename:
        return None

    suffix = Path(file.filename).suffix.lower()
    if suffix not in RESUME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Resume must be a PDF, DOC, or DOCX file",
        )

    content = await file.read(MAX_RESUME_BYTES + 1)
    if len(content) > MAX_RESUME_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Resume file must be 5 MB or smaller",
        )
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Resume file is empty",
        )

    RESUME_DIR.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{suffix}"
    (RESUME_DIR / stored_name).write_bytes(content)
    return {
        "filename": Path(file.filename).name,
        "stored_filename": stored_name,
        "content_type": RESUME_TYPES[suffix],
        "size": len(content),
    }


def upsert_web_lead(
    db: Session,
    *,
    form: str,
    payload: dict[str, Any],
    metadata: dict[str, Any],
    standard: dict[str, Any],
    tags: list[str],
    notes: str | None = None,
) -> tuple[Lead, bool]:
    email = _normalize_email(str(payload.get("email") or ""))
    lead = db.query(Lead).filter(func.lower(Lead.email) == email).first()
    created = lead is None

    if created:
        lead = Lead(email=email, source=SOURCE_WEBSITE, lead_status="new")
        db.add(lead)
    else:
        lead.is_active = True
        lead.email = email
        lead.source = SOURCE_WEBSITE

    _fill_missing(lead, standard)
    lead.tags = _merge_tags(lead.tags, [SOURCE_WEBSITE, f"website-{form}", *tags])
    lead.notes = _merge_notes(lead.notes, notes)

    raw = _load_raw_payload(lead.raw_payload)
    forms = raw.get("forms")
    submissions = raw.get("submissions")
    if not isinstance(forms, dict):
        forms = {}
    if not isinstance(submissions, list):
        submissions = []

    submitted_at = datetime.now(timezone.utc).isoformat()
    forms[form] = payload
    submissions.append(
        {
            "form": form,
            "submitted_at": submitted_at,
            "payload": payload,
            "metadata": metadata,
        }
    )
    submissions = submissions[-MAX_SUBMISSIONS:]

    raw["web_lead"] = True
    raw["forms"] = forms
    raw["submissions"] = submissions
    lead.raw_payload = json.dumps(raw, ensure_ascii=False)

    db.commit()
    db.refresh(lead)
    return lead, created
