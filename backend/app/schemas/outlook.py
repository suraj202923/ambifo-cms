from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class OutlookConfig(BaseModel):
    tenant_id: str = ""
    client_id: str = ""
    redirect_uri: str = ""
    enabled: bool = False
    client_secret_set: bool = False


class OutlookStatus(BaseModel):
    connected: bool = False
    email: str | None = None
    display_name: str | None = None
    expires_at: datetime | None = None
    scopes: str | None = None
    configured: bool = False


class OutlookAuthUrl(BaseModel):
    url: str


class FreeBusySlotIn(BaseModel):
    label: str = Field(max_length=80)
    start_at: datetime
    end_at: datetime


class FreeBusyRequest(BaseModel):
    emails: list[EmailStr] = Field(min_length=1, max_length=20)
    slots: list[FreeBusySlotIn] = Field(min_length=1, max_length=10)


class FreeBusySlotOut(BaseModel):
    label: str
    start_at: datetime
    end_at: datetime
    is_free: bool
    busy: list[str] = []


class FreeBusyResult(BaseModel):
    slots: list[FreeBusySlotOut]


class SuggestRequest(BaseModel):
    attendees: list[EmailStr] = Field(default_factory=list, max_length=20)
    duration_min: int = Field(default=30, ge=15, le=240)
    count: int = Field(default=3, ge=1, le=5)


class SuggestedSlot(BaseModel):
    label: str
    start_at: datetime
    end_at: datetime
    is_free: bool


class SuggestResult(BaseModel):
    slots: list[SuggestedSlot]
    configured: bool = True
