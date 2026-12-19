from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models.outlook import OutlookOAuthState, OutlookToken
from ..models.user import User
from ..schemas.outlook import (
    FreeBusyRequest,
    FreeBusyResult,
    FreeBusySlotOut,
    OutlookAuthUrl,
    OutlookStatus,
    SuggestRequest,
    SuggestResult,
    SuggestedSlot,
)
from ..services import outlook as outlook_service

router = APIRouter(prefix="/api/outlook", tags=["outlook"])
public_router = APIRouter(prefix="/api/outlook", tags=["outlook"])


@router.get("/status", response_model=OutlookStatus)
def outlook_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return outlook_service.status(db, current_user)


@router.get("/auth/url", response_model=OutlookAuthUrl)
def auth_url(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not outlook_service.is_configured(db):
        raise HTTPException(status_code=400, detail="Outlook integration is not configured")
    state = token_urlsafe(32)
    verifier = token_urlsafe(48)
    config = outlook_service.get_config(db)
    db.add(
        OutlookOAuthState(
            state=state,
            user_id=current_user.id,
            code_verifier=verifier,
            redirect_uri=config["redirect_uri"],
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
            created_at=datetime.now(timezone.utc),
        )
    )
    db.commit()
    return OutlookAuthUrl(url=outlook_service.build_auth_url(db, state, verifier))


@public_router.get("/callback")
def oauth_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
):
    from fastapi.responses import RedirectResponse
    from ..config import settings

    frontend = f"{settings.frontend_url.rstrip('/')}/meetings"
    if error or not code or not state:
        return RedirectResponse(f"{frontend}?outlook=error")
    record = db.query(OutlookOAuthState).filter(OutlookOAuthState.state == state).first()
    if not record or record.expires_at < datetime.now(timezone.utc):
        if record:
            db.delete(record)
            db.commit()
        return RedirectResponse(f"{frontend}?outlook=expired")
    user = db.get(User, record.user_id)
    if not user:
        db.delete(record)
        db.commit()
        return RedirectResponse(f"{frontend}?outlook=error")
    try:
        outlook_service.exchange_code(db, user, record, code)
    except HTTPException:
        db.delete(record)
        db.commit()
        return RedirectResponse(f"{frontend}?outlook=error")
    db.delete(record)
    db.commit()
    return RedirectResponse(f"{frontend}?outlook=connected")


@router.post("/disconnect", status_code=status.HTTP_204_NO_CONTENT)
def disconnect(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = (
        db.query(OutlookOAuthState)
        .filter(OutlookOAuthState.user_id == current_user.id)
        .all()
    )
    for item in record:
        db.delete(item)
    token = db.query(OutlookToken).filter(OutlookToken.user_id == current_user.id).first()
    if token:
        db.delete(token)
    db.commit()


@router.post("/free-busy", response_model=FreeBusyResult)
def free_busy(
    payload: FreeBusyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    slots: list[FreeBusySlotOut] = []
    for slot in payload.slots:
        busy = outlook_service.get_free_busy(
            db, current_user, payload.emails, slot.start_at, slot.end_at
        )
        slots.append(
            FreeBusySlotOut(
                label=slot.label,
                start_at=slot.start_at,
                end_at=slot.end_at,
                is_free=not busy,
                busy=busy,
            )
        )
    return FreeBusyResult(slots=slots)


@router.post("/suggest", response_model=SuggestResult)
def suggest_slots(
    payload: SuggestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    outlook_service.get_access_token(db, current_user)
    now = datetime.now(timezone.utc)
    candidates: list[datetime] = []
    day = now + timedelta(days=1)
    while len(candidates) < payload.count:
        if day.weekday() < 5:
            for hour in (9, 11, 14, 16):
                candidate = day.replace(hour=hour, minute=0, second=0, microsecond=0)
                if candidate > now:
                    candidates.append(candidate)
        day += timedelta(days=1)
    slots: list[SuggestedSlot] = []
    for index, start in enumerate(candidates[: payload.count * 2]):
        end = start + timedelta(minutes=payload.duration_min)
        busy = (
            outlook_service.get_free_busy(db, current_user, payload.attendees, start, end)
            if payload.attendees
            else []
        )
        slots.append(
            SuggestedSlot(
                label=f"Option {len(slots) + 1}",
                start_at=start,
                end_at=end,
                is_free=not busy,
            )
        )
        if sum(1 for item in slots if item.is_free) >= payload.count:
            break
    return SuggestResult(slots=slots)
