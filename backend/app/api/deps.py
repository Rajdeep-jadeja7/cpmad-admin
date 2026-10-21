from datetime import datetime, timezone
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedTokenPayload, verify_supabase_jwt
from app.db.session import get_db
from app.models.admin_user import (
    Admin2faChallenge,
    AdminAuditLog,
    AdminUser,
    AdminVerifiedSession,
)

bearer_scheme = HTTPBearer(auto_error=False)
ALLOWED_ADMIN_ROLES = {"admin", "super_admin"}


def as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _record_audit_event(
    db: Session,
    *,
    event_type: str,
    request: Request,
    admin_user_id: UUID | None = None,
    email: str | None = None,
    details: str | None = None,
) -> None:
    forwarded_for = request.headers.get("x-forwarded-for")
    ip_address = (
        forwarded_for.split(",")[0].strip()
        if forwarded_for
        else (request.client.host if request.client else None)
    )
    user_agent = request.headers.get("user-agent")
    log = AdminAuditLog(
        admin_user_id=admin_user_id,
        email=email,
        event_type=event_type,
        ip_address=ip_address[:64] if ip_address else None,
        user_agent=user_agent[:512] if user_agent else None,
        details=details,
    )
    db.add(log)
    db.commit()


def get_verified_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedTokenPayload:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "not_authenticated", "message": "Authorization Bearer token is required."},
            headers={"WWW-Authenticate": "Bearer"},
        )
    return verify_supabase_jwt(credentials.credentials, settings)


def get_authenticated_admin_record(
    request: Request,
    token_payload: AuthenticatedTokenPayload = Depends(get_verified_token),
    db: Session = Depends(get_db),
) -> tuple[AdminUser, AuthenticatedTokenPayload]:
    """Validate Supabase JWT user against active admin_users record (Step 1 or Step 2)."""
    admin = db.get(AdminUser, token_payload.user_id)
    if admin is None:
        _record_audit_event(
            db,
            event_type="access_denied",
            request=request,
            email=token_payload.email,
            details="Authenticated Supabase user is not provisioned in admin_users.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "admin_access_required",
                "message": "This account does not have BakeBridge administrator permissions.",
            },
        )

    if admin.email.strip().lower() != token_payload.email:
        _record_audit_event(
            db,
            event_type="access_denied",
            request=request,
            admin_user_id=admin.id,
            email=token_payload.email,
            details="Token email does not match provisioned admin record.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "admin_identity_mismatch",
                "message": "Administrator identity verification failed.",
            },
        )

    if not admin.is_active:
        _record_audit_event(
            db,
            event_type="access_denied",
            request=request,
            admin_user_id=admin.id,
            email=admin.email,
            details="Administrator account is inactive.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "admin_account_disabled",
                "message": "Your administrator account has been deactivated.",
            },
        )

    if admin.role not in ALLOWED_ADMIN_ROLES:
        _record_audit_event(
            db,
            event_type="access_denied",
            request=request,
            admin_user_id=admin.id,
            email=admin.email,
            details=f"Unauthorized role: {admin.role}",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "insufficient_role",
                "message": "Insufficient administrator role permissions.",
            },
        )

    return admin, token_payload


def get_current_admin(
    request: Request,
    auth_ctx: tuple[AdminUser, AuthenticatedTokenPayload] = Depends(get_authenticated_admin_record),
    db: Session = Depends(get_db),
) -> AdminUser:
    """Require both active admin_users record AND completed Email OTP 2FA session."""
    admin, token_payload = auth_ctx

    if token_payload.session_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "invalid_session",
                "message": "Authentication session identifier is missing. Please sign in again.",
            },
            headers={"WWW-Authenticate": "Bearer"},
        )

    verified_session = db.get(AdminVerifiedSession, token_payload.session_id)
    if verified_session is not None:
        if verified_session.admin_user_id != admin.id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"code": "invalid_session", "message": "Session ownership mismatch."},
                headers={"WWW-Authenticate": "Bearer"},
            )
        if verified_session.revoked_at is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "code": "session_revoked",
                    "message": "This session has been signed out. Please sign in again.",
                },
                headers={"WWW-Authenticate": "Bearer"},
            )
        return admin

    # Check if there is an active pending 2FA challenge for this admin/step-1 session
    now = datetime.now(timezone.utc)
    pending_challenge = db.scalar(
        select(Admin2faChallenge)
        .where(
            Admin2faChallenge.admin_user_id == admin.id,
            Admin2faChallenge.status == "pending",
        )
        .order_by(Admin2faChallenge.created_at.desc())
    )

    detail: dict[str, str] = {
        "code": "two_factor_required",
        "message": "Email two-factor verification is required before accessing the admin portal.",
        "email": admin.email,
    }
    if pending_challenge is not None and as_utc(pending_challenge.expires_at) > now:
        detail["challenge_id"] = str(pending_challenge.id)

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=detail,
    )
