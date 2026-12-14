import logging
import time
from datetime import datetime, timezone

from sqlalchemy import or_

from ..database import SessionLocal
from ..models.crm import Customer
from ..models.email import EmailBulkCsvExecution, EmailLog
from .email_sender import EmailResult, send_html_email
from .lead_sync import ensure_lead_for_recipient, touch_lead_emailed

logger = logging.getLogger(__name__)

PENDING_QUEUE_STATUSES = ("queued", "bulk", "bulk_retry")

QUEUED_STATUS = "queued"

MAX_ATTEMPTS = 3

# Delay applied after failed attempt 1 and attempt 2 respectively. The third
# attempt is final - there is no delay after it.
RETRY_DELAYS = (3.0, 5.0)

# Gap between two different emails (2s => one send every two seconds).
SEND_GAP_SECONDS = 2.0


def now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_pending(db, session_factory=SessionLocal) -> int:
    """Migrate legacy fake-'accepted' rows into the real queued pipeline."""
    rows = db.query(EmailLog).filter(EmailLog.status == "accepted").all()
    for row in rows:
        row.status = QUEUED_STATUS
        if row.queue_status not in PENDING_QUEUE_STATUSES:
            row.queue_status = "queued"
    db.commit()
    return len(rows)


def _split_emails(value: str | None) -> list[str]:
    if not value:
        return []
    return [e.strip() for e in value.split(",") if e.strip()]


def process_one(db) -> EmailLog | None:
    log = (
        db.query(EmailLog)
        .outerjoin(EmailBulkCsvExecution, EmailLog.csv_execution_id == EmailBulkCsvExecution.id)
        .filter(
            EmailLog.status == QUEUED_STATUS,
            EmailLog.queue_status.in_(PENDING_QUEUE_STATUSES),
            or_(
                EmailLog.csv_execution_id.is_(None),
                EmailBulkCsvExecution.scheduled_at.is_(None),
                EmailBulkCsvExecution.scheduled_at <= now(),
            ),
        )
        .order_by(EmailLog.created_at.asc())
        .first()
    )
    if not log:
        return None

    log.status = "processing"
    db.commit()
    db.refresh(log)

    prior_retries = log.retry_count or 0
    attempts = 0
    result = EmailResult(False, "failed", "no attempt made")

    for attempt in range(1, MAX_ATTEMPTS + 1):
        attempts = attempt
        try:
            result = send_html_email(
                db,
                log.recipient_email,
                log.subject,
                log.body,
                cc_emails=_split_emails(log.cc_emails),
                bcc_emails=_split_emails(log.bcc_emails),
            )
        except Exception as exc:  # noqa: BLE001 - never let one email stop the queue
            logger.exception(
                "[email-worker] attempt %d/%d crashed for %s", attempt, MAX_ATTEMPTS, log.recipient_email
            )
            result = EmailResult(False, "failed", str(exc))

        if result.success:
            break
        if result.status == "unsubscribed":
            break
        if attempt < MAX_ATTEMPTS:
            delay = RETRY_DELAYS[attempt - 1]
            logger.warning(
                "[email-worker] attempt %d/%d failed for %s: %s (retrying in %ss)",
                attempt,
                MAX_ATTEMPTS,
                log.recipient_email,
                result.error or result.status,
                delay,
            )
            log.retry_count = prior_retries + (attempt - 1)
            log.error_message = f"attempt {attempt}/{MAX_ATTEMPTS} failed: {result.error or result.status}"
            db.commit()
            time.sleep(delay)

    retries_used = max(0, attempts - 1)
    log.status = result.status
    log.retry_count = prior_retries + retries_used
    if result.success:
        log.error_message = None
    else:
        log.error_message = (
            f"{result.error or 'send failed'} "
            f"(after {attempts} attempt{'s' if attempts != 1 else ''})"
        )
    db.commit()

    _post_touch(db, log)
    return log


def _post_touch(db, log: EmailLog) -> None:
    recipient = (log.recipient_email or "").strip().lower()
    if recipient:
        customer = db.get(Customer, log.customer_id) if log.customer_id else None
        lead = ensure_lead_for_recipient(
            db,
            email=recipient,
            customer=customer,
            source=f"email-{log.email_type}",
        )
        if lead is not None:
            log.lead_id = lead.id
            touch_lead_emailed(lead, status=log.status)

    if log.csv_execution_id:
        execution = db.get(EmailBulkCsvExecution, log.csv_execution_id)
        if execution:
            if log.status == "sent":
                execution.sent_rows += 1
            elif log.status == "failed":
                execution.failed_rows += 1
    db.commit()


def worker_once(db, max_jobs: int = 100) -> int:
    normalize_pending(db)
    processed = 0
    while processed < max_jobs:
        log = process_one(db)
        if log is None:
            break
        processed += 1
        if processed < max_jobs:
            time.sleep(SEND_GAP_SECONDS)
    return processed


def run_worker_forever(poll_interval: float = 0.2) -> None:
    logger.info(
        "[email-worker] started (poll %ss, send gap %ss, up to %d attempts, retry delays %s)",
        poll_interval,
        SEND_GAP_SECONDS,
        MAX_ATTEMPTS,
        RETRY_DELAYS,
    )
    while True:
        db = SessionLocal()
        try:
            processed = worker_once(db)
            if processed:
                logger.info("[email-worker] processed %d queued email(s)", processed)
        except KeyboardInterrupt:
            logger.info("[email-worker] stopped")
            raise
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            logger.error("[email-worker] error: %s", exc)
        finally:
            db.close()
        time.sleep(poll_interval)


if __name__ == "__main__":
    run_worker_forever()