from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr


class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    last_login_at: datetime | None = None
    created_at: datetime


class TwoFactorStartResponse(BaseModel):
    challenge_id: UUID
    email: EmailStr
    expires_in_seconds: int


class TwoFactorCompleteRequest(BaseModel):
    challenge_id: UUID


class VerifySessionResponse(BaseModel):
    verified: bool
    admin: AdminUserOut


class LogoutResponse(BaseModel):
    status: str


class DashboardModulePlaceholder(BaseModel):
    key: str
    title: str
    description: str
    status: str


class DashboardSummaryResponse(BaseModel):
    admin: AdminUserOut
    environment: str
    message: str
    modules: list[DashboardModulePlaceholder]
