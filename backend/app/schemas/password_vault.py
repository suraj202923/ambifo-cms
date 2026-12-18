from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PasswordCategory(StrEnum):
    aws_account = "aws_account"
    banking_account = "banking_account"
    contact = "contact"
    other = "other"


class SharePermission(StrEnum):
    view = "view"
    edit = "edit"


class AuditAction(StrEnum):
    created = "created"
    viewed = "viewed"
    revealed = "revealed"
    copied = "copied"
    updated = "updated"
    deleted = "deleted"
    shared = "shared"
    unshared = "unshared"
    imported = "imported"
    exported = "exported"
    totp_used = "totp_used"
    rotated = "rotated"


def _require_aws_fields(fields: dict[str, object], names: list[str]) -> None:
    missing = [name for name in names if not fields.get(name) or not str(fields[name]).strip()]
    if missing:
        raise ValueError("AWS accounts require: " + ", ".join(missing))


class PasswordEntryCreate(BaseModel):
    category: PasswordCategory
    title: str = Field(min_length=1, max_length=255)
    username: str | None = Field(default=None, max_length=255)
    password: str = Field(min_length=1, max_length=4096)
    website: str | None = Field(default=None, max_length=500)
    tag: str | None = Field(default=None, max_length=120)
    notes: str | None = None
    rotation_days: int = Field(default=90, ge=1, le=3650)
    totp_secret: str | None = Field(default=None, max_length=512)

    @model_validator(mode="after")
    def require_aws_fields(self) -> "PasswordEntryCreate":
        if self.category == PasswordCategory.aws_account:
            _require_aws_fields(
                {
                    "title": self.title,
                    "username": self.username,
                    "password": self.password,
                    "website": self.website,
                    "tag": self.tag,
                },
                ["title", "username", "password", "website", "tag"],
            )
        return self


class PasswordEntryUpdate(BaseModel):
    category: PasswordCategory
    title: str = Field(min_length=1, max_length=255)
    username: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, max_length=4096)
    website: str | None = Field(default=None, max_length=500)
    tag: str | None = Field(default=None, max_length=120)
    notes: str | None = None
    rotation_days: int = Field(default=90, ge=1, le=3650)
    totp_secret: str | None = Field(default=None, max_length=512)
    clear_totp: bool = False

    @model_validator(mode="after")
    def require_aws_fields(self) -> "PasswordEntryUpdate":
        if self.category == PasswordCategory.aws_account:
            _require_aws_fields(
                {
                    "title": self.title,
                    "username": self.username,
                    "website": self.website,
                    "tag": self.tag,
                },
                ["title", "username", "website", "tag"],
            )
        return self


class PasswordEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    owner_username: str | None = None
    created_by: str | None = None
    updated_by: str | None = None
    category: PasswordCategory
    title: str
    username: str | None = None
    website: str | None = None
    tag: str | None = None
    notes: str | None = None
    has_password: bool = True
    has_totp: bool = False
    password: str | None = None
    rotation_days: int = 90
    password_updated_at: datetime | None = None
    expires_at: datetime | None = None
    days_until_expiry: int | None = None
    rotation_status: str = "ok"
    can_edit: bool = False
    is_owner: bool = False
    shared_by: str | None = None
    created_at: datetime
    updated_at: datetime


class RevealOut(BaseModel):
    password: str
    totp_secret: str | None = None


class TotpOut(BaseModel):
    code: str
    seconds_remaining: int


class VaultUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    full_name: str | None = None
    is_admin: bool = False


class ShareIn(BaseModel):
    user_id: int
    permission: SharePermission = SharePermission.view


class SharesUpdate(BaseModel):
    shares: list[ShareIn]


class ShareOut(BaseModel):
    user_id: int
    username: str
    email: str
    full_name: str | None = None
    permission: SharePermission
    created_at: datetime


class AuditOut(BaseModel):
    id: int
    entry_id: int | None = None
    entry_title: str
    action: AuditAction
    actor: str | None = None
    target: str | None = None
    detail: str | None = None
    created_at: datetime


class VaultSummary(BaseModel):
    total: int
    by_category: dict[str, int]
    due_soon: int
    overdue: int
    shared: int
    totp_enabled: int


class ImportEntry(BaseModel):
    category: PasswordCategory
    title: str = Field(min_length=1, max_length=255)
    username: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, max_length=4096)
    password_encrypted: str | None = None
    website: str | None = Field(default=None, max_length=500)
    tag: str | None = Field(default=None, max_length=120)
    notes: str | None = None
    rotation_days: int = Field(default=90, ge=1, le=3650)
    totp_secret: str | None = Field(default=None, max_length=512)
    totp_secret_encrypted: str | None = None

    @model_validator(mode="after")
    def require_secret(self) -> "ImportEntry":
        if not self.password and not self.password_encrypted:
            raise ValueError("Each import entry needs password or password_encrypted")
        return self


class ImportPayload(BaseModel):
    entries: list[ImportEntry] = Field(max_length=2000)


class ImportResult(BaseModel):
    imported: int
    skipped: int
