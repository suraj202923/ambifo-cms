from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models.password_vault import PasswordVaultAudit, PasswordVaultEntry, PasswordVaultShare
from ..models.user import User
from ..schemas.password_vault import (
    AuditAction,
    AuditOut,
    ImportPayload,
    ImportResult,
    PasswordCategory,
    PasswordEntryCreate,
    PasswordEntryOut,
    PasswordEntryUpdate,
    RevealOut,
    ShareOut,
    SharesUpdate,
    TotpOut,
    VaultSummary,
    VaultUserOut,
)
from ..services.password_vault import (
    VaultKeyMismatch,
    decrypt_secret,
    encrypt_secret,
    generate_password,
)
from ..services.totp import generate_totp, new_totp_secret

router = APIRouter(prefix="/api/passwords", tags=["password-vault"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _log(
    db: Session,
    entry: PasswordVaultEntry | None,
    action: AuditAction,
    user: User,
    detail: str | None = None,
    target: str | None = None,
    entry_id: int | None = None,
    entry_title: str | None = None,
) -> None:
    db.add(
        PasswordVaultAudit(
            entry_id=entry.id if entry else entry_id,
            entry_title=entry.title if entry else (entry_title or "Unknown entry"),
            action=action.value,
            actor_id=user.id,
            actor=user.username,
            target=target,
            detail=detail,
            created_at=_now(),
        )
    )


def _share_for(db: Session, entry_id: int, user: User) -> PasswordVaultShare | None:
    return (
        db.query(PasswordVaultShare)
        .filter(
            PasswordVaultShare.entry_id == entry_id,
            PasswordVaultShare.user_id == user.id,
        )
        .first()
    )


def _can_view(db: Session, entry: PasswordVaultEntry, user: User) -> bool:
    return user.is_admin or entry.owner_id == user.id or _share_for(db, entry.id, user) is not None


def _can_edit(db: Session, entry: PasswordVaultEntry, user: User) -> bool:
    if user.is_admin or entry.owner_id == user.id:
        return True
    share = _share_for(db, entry.id, user)
    return share is not None and share.permission == "edit"


def _accessible_or_404(db: Session, entry_id: int, user: User) -> PasswordVaultEntry:
    entry = db.get(PasswordVaultEntry, entry_id)
    if not entry or not _can_view(db, entry, user):
        raise HTTPException(status_code=404, detail="Password entry not found")
    return entry


def _editable_or_404(db: Session, entry_id: int, user: User) -> PasswordVaultEntry:
    entry = _accessible_or_404(db, entry_id, user)
    if not _can_edit(db, entry, user):
        raise HTTPException(status_code=403, detail="Edit permission required")
    return entry


def _decrypt(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return decrypt_secret(value)
    except VaultKeyMismatch as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc


def _entry_out(
    db: Session,
    entry: PasswordVaultEntry,
    user: User,
    include_secret: bool = False,
) -> PasswordEntryOut:
    owner = db.get(User, entry.owner_id)
    share = _share_for(db, entry.id, user)
    password_updated = entry.password_updated_at or entry.updated_at or entry.created_at
    expires_at = password_updated + timedelta(days=entry.rotation_days or 90)
    days_left = (expires_at - _now()).days
    if days_left < 0:
        rotation_status = "overdue"
    elif days_left <= 7:
        rotation_status = "due_soon"
    else:
        rotation_status = "ok"
    password = _decrypt(entry.password_encrypted) if include_secret else None
    return PasswordEntryOut(
        id=entry.id,
        owner_id=entry.owner_id,
        owner_username=owner.username if owner else None,
        created_by=entry.created_by,
        updated_by=entry.updated_by,
        category=entry.category,
        title=entry.title,
        username=entry.username,
        website=entry.website,
        tag=entry.tag,
        notes=entry.notes,
        has_password=bool(entry.password_encrypted),
        has_totp=bool(entry.totp_secret_encrypted),
        password=password,
        rotation_days=entry.rotation_days or 90,
        password_updated_at=password_updated,
        expires_at=expires_at,
        days_until_expiry=days_left,
        rotation_status=rotation_status,
        can_edit=_can_edit(db, entry, user),
        is_owner=entry.owner_id == user.id,
        shared_by=owner.username if share and entry.owner_id != user.id else None,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
    )


def _accessible_query(db: Session, user: User):
    query = db.query(PasswordVaultEntry)
    if user.is_admin:
        return query
    shared_ids = [
        value
        for (value,) in db.query(PasswordVaultShare.entry_id)
        .filter(PasswordVaultShare.user_id == user.id)
        .all()
    ]
    return query.filter(
        or_(PasswordVaultEntry.owner_id == user.id, PasswordVaultEntry.id.in_(shared_ids))
    )


@router.get("/summary", response_model=VaultSummary)
def summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    entries = _accessible_query(db, current_user).all()
    by_category = {category.value: 0 for category in PasswordCategory}
    for entry in entries:
        by_category[entry.category] = by_category.get(entry.category, 0) + 1
    def count_status(status: str) -> int:
        total = 0
        for entry in entries:
            updated = entry.password_updated_at or entry.updated_at or entry.created_at
            days = (updated + timedelta(days=entry.rotation_days or 90) - _now()).days
            if status == "overdue" and days < 0:
                total += 1
            elif status == "due_soon" and 0 <= days <= 7:
                total += 1
        return total
    return VaultSummary(
        total=len(entries),
        by_category=by_category,
        due_soon=count_status("due_soon"),
        overdue=count_status("overdue"),
        shared=db.query(PasswordVaultShare)
        .filter(PasswordVaultShare.entry_id.in_([entry.id for entry in entries]))
        .count(),
        totp_enabled=sum(1 for entry in entries if entry.totp_secret_encrypted),
    )


@router.get("/users", response_model=list[VaultUserOut])
def list_users(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return (
        db.query(User)
        .filter(User.is_active.is_(True))
        .order_by(User.username.asc())
        .all()
    )


@router.get("/generate")
def generate(
    length: int = Query(default=20, ge=8, le=128),
    upper: bool = True,
    lower: bool = True,
    digits: bool = True,
    symbols: bool = True,
    _user: User = Depends(get_current_user),
):
    return {"password": generate_password(length, upper, lower, digits, symbols)}


@router.get("/totp-secret")
def totp_secret(_user: User = Depends(get_current_user)):
    return {"secret": new_totp_secret()}


@router.get("/audit", response_model=list[AuditOut])
def list_audit(
    entry_id: int | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(PasswordVaultAudit)
    if not current_user.is_admin:
        accessible_ids = [entry.id for entry in _accessible_query(db, current_user).all()]
        query = query.filter(
            or_(
                PasswordVaultAudit.actor_id == current_user.id,
                PasswordVaultAudit.entry_id.in_(accessible_ids),
            )
        )
    if entry_id:
        query = query.filter(PasswordVaultAudit.entry_id == entry_id)
    return query.order_by(PasswordVaultAudit.created_at.desc(), PasswordVaultAudit.id.desc()).limit(limit).all()


@router.get("/export")
def export_entries(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    entries = (
        db.query(PasswordVaultEntry)
        .filter(PasswordVaultEntry.owner_id == current_user.id)
        .order_by(PasswordVaultEntry.id.asc())
        .all()
    )
    _log(db, None, AuditAction.exported, current_user, detail=f"{len(entries)} entries", entry_title="Vault export")
    db.commit()
    return {
        "format": "ambifo-password-vault",
        "version": 1,
        "exported_at": _now().isoformat(),
        "entries": [
            {
                "category": entry.category,
                "title": entry.title,
                "username": entry.username,
                "password_encrypted": entry.password_encrypted,
                "totp_secret_encrypted": entry.totp_secret_encrypted,
                "website": entry.website,
                "tag": entry.tag,
                "notes": entry.notes,
                "rotation_days": entry.rotation_days,
            }
            for entry in entries
        ],
    }


@router.post("/import", response_model=ImportResult)
def import_entries(
    payload: ImportPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    imported = 0
    skipped = 0
    for item in payload.entries:
        exists = (
            db.query(PasswordVaultEntry)
            .filter(
                PasswordVaultEntry.owner_id == current_user.id,
                PasswordVaultEntry.category == item.category.value,
                PasswordVaultEntry.title == item.title,
            )
            .first()
        )
        if exists:
            skipped += 1
            continue
        encrypted = item.password_encrypted or encrypt_secret(item.password or "")
        totp_encrypted = item.totp_secret_encrypted or (
            encrypt_secret(item.totp_secret) if item.totp_secret else None
        )
        entry = PasswordVaultEntry(
            owner_id=current_user.id,
            created_by=current_user.username,
            updated_by=current_user.username,
            category=item.category.value,
            title=item.title,
            username=item.username or None,
            password_encrypted=encrypted,
            totp_secret_encrypted=totp_encrypted,
            website=item.website or None,
            tag=item.tag or None,
            notes=item.notes or None,
            rotation_days=item.rotation_days,
            password_updated_at=_now(),
        )
        _log(db, entry, AuditAction.imported, current_user, detail=item.title)
        db.add(entry)
        imported += 1
    db.commit()
    return ImportResult(imported=imported, skipped=skipped)


@router.get("", response_model=list[PasswordEntryOut])
def list_entries(
    category: PasswordCategory | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = _accessible_query(db, current_user)
    if category:
        query = query.filter(PasswordVaultEntry.category == category.value)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                PasswordVaultEntry.title.ilike(term),
                PasswordVaultEntry.username.ilike(term),
                PasswordVaultEntry.website.ilike(term),
                PasswordVaultEntry.tag.ilike(term),
                PasswordVaultEntry.notes.ilike(term),
            )
        )
    entries = query.order_by(PasswordVaultEntry.title.asc()).all()
    return [_entry_out(db, entry, current_user) for entry in entries]


@router.post("", response_model=PasswordEntryOut, status_code=status.HTTP_201_CREATED)
def create_entry(
    payload: PasswordEntryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    entry = PasswordVaultEntry(
        owner_id=current_user.id,
        created_by=current_user.username,
        updated_by=current_user.username,
        category=payload.category.value,
        title=payload.title.strip(),
        username=payload.username or None,
        password_encrypted=encrypt_secret(payload.password),
        totp_secret_encrypted=encrypt_secret(payload.totp_secret) if payload.totp_secret else None,
        website=payload.website or None,
        tag=payload.tag or None,
        notes=payload.notes or None,
        rotation_days=payload.rotation_days,
        password_updated_at=_now(),
    )
    _log(db, entry, AuditAction.created, current_user)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _entry_out(db, entry, current_user)


@router.get("/{entry_id}", response_model=PasswordEntryOut)
def get_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    entry = _accessible_or_404(db, entry_id, current_user)
    _log(db, entry, AuditAction.viewed, current_user)
    db.commit()
    return _entry_out(db, entry, current_user)


@router.post("/{entry_id}/reveal", response_model=RevealOut)
def reveal_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    entry = _accessible_or_404(db, entry_id, current_user)
    _log(db, entry, AuditAction.revealed, current_user)
    db.commit()
    return RevealOut(
        password=_decrypt(entry.password_encrypted) or "",
        totp_secret=_decrypt(entry.totp_secret_encrypted) if _can_edit(db, entry, current_user) else None,
    )


@router.get("/{entry_id}/totp", response_model=TotpOut)
def totp_code(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    entry = _accessible_or_404(db, entry_id, current_user)
    secret = _decrypt(entry.totp_secret_encrypted)
    if not secret:
        raise HTTPException(status_code=404, detail="No TOTP secret configured")
    try:
        code, remaining = generate_totp(secret)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _log(db, entry, AuditAction.totp_used, current_user)
    db.commit()
    return TotpOut(code=code, seconds_remaining=remaining)


@router.post("/{entry_id}/audit", status_code=status.HTTP_204_NO_CONTENT)
def log_copy(
    entry_id: int,
    action: AuditAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    entry = _accessible_or_404(db, entry_id, current_user)
    if action != AuditAction.copied:
        raise HTTPException(status_code=400, detail="Only copy events can be logged here")
    _log(db, entry, AuditAction.copied, current_user, detail="Secret copied to clipboard")
    db.commit()


@router.get("/{entry_id}/shares", response_model=list[ShareOut])
def list_shares(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    entry = _editable_or_404(db, entry_id, current_user)
    shares = db.query(PasswordVaultShare).filter(PasswordVaultShare.entry_id == entry.id).all()
    result: list[ShareOut] = []
    for share in shares:
        user = db.get(User, share.user_id)
        if user:
            result.append(
                ShareOut(
                    user_id=user.id,
                    username=user.username,
                    email=user.email,
                    full_name=user.full_name,
                    permission=share.permission,
                    created_at=share.created_at,
                )
            )
    return result


@router.put("/{entry_id}/shares", response_model=list[ShareOut])
def update_shares(
    entry_id: int,
    payload: SharesUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    entry = _editable_or_404(db, entry_id, current_user)
    desired = {item.user_id: item.permission.value for item in payload.shares}
    current = {
        share.user_id: share.permission
        for share in db.query(PasswordVaultShare)
        .filter(PasswordVaultShare.entry_id == entry.id)
        .all()
    }
    for user_id, permission in desired.items():
        target = db.get(User, user_id)
        if not target or not target.is_active:
            raise HTTPException(status_code=404, detail=f"User {user_id} not found")
        if user_id == entry.owner_id:
            continue
        if user_id in current:
            if current[user_id] != permission:
                current_share = (
                    db.query(PasswordVaultShare)
                    .filter(
                        PasswordVaultShare.entry_id == entry.id,
                        PasswordVaultShare.user_id == user_id,
                    )
                    .first()
                )
                if current_share:
                    current_share.permission = permission
                    _log(
                        db,
                        entry,
                        AuditAction.shared,
                        current_user,
                        detail=f"permission -> {permission}",
                        target=target.username,
                    )
        else:
            db.add(
                PasswordVaultShare(
                    entry_id=entry.id,
                    user_id=user_id,
                    permission=permission,
                    created_by=current_user.username,
                )
            )
            _log(
                db,
                entry,
                AuditAction.shared,
                current_user,
                detail=f"permission {permission}",
                target=target.username,
            )
    for user_id in set(current) - set(desired):
        share = (
            db.query(PasswordVaultShare)
            .filter(
                PasswordVaultShare.entry_id == entry.id,
                PasswordVaultShare.user_id == user_id,
            )
            .first()
        )
        target = db.get(User, user_id)
        if share:
            db.delete(share)
            _log(
                db,
                entry,
                AuditAction.unshared,
                current_user,
                target=target.username if target else None,
            )
    db.commit()
    return list_shares(entry_id, db, current_user)


@router.put("/{entry_id}", response_model=PasswordEntryOut)
def update_entry(
    entry_id: int,
    payload: PasswordEntryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    entry = _editable_or_404(db, entry_id, current_user)
    password_changed = bool(payload.password)
    entry.category = payload.category.value
    entry.title = payload.title.strip()
    entry.username = payload.username or None
    if password_changed:
        entry.password_encrypted = encrypt_secret(payload.password or "")
        entry.password_updated_at = _now()
    if payload.clear_totp:
        entry.totp_secret_encrypted = None
    elif payload.totp_secret:
        entry.totp_secret_encrypted = encrypt_secret(payload.totp_secret)
    entry.website = payload.website or None
    entry.tag = payload.tag or None
    entry.notes = payload.notes or None
    entry.rotation_days = payload.rotation_days
    entry.updated_by = current_user.username
    _log(
        db,
        entry,
        AuditAction.rotated if password_changed else AuditAction.updated,
        current_user,
    )
    db.commit()
    db.refresh(entry)
    return _entry_out(db, entry, current_user)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    entry = _editable_or_404(db, entry_id, current_user)
    _log(db, entry, AuditAction.deleted, current_user)
    db.delete(entry)
    db.commit()
