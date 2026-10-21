from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    _record_audit_event,
    as_utc,
    get_authenticated_admin_record,
    get_current_admin,
)
from app.core.security import AuthenticatedTokenPayload
from app.db.session import get_db
from app.models.admin_user import Admin2faChallenge, AdminUser, AdminVerifiedSession
from app.schemas.auth import (
    AdminUserOut,
    LogoutResponse,
    TwoFactorCompleteRequest,
    TwoFactorStartResponse,
    VerifySessionResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
TWO_FACTOR_TTL_SECONDS = 600


@router.post("/2fa/start", response_model=TwoFactorStartResponse)
def start_two_factor_challenge(
    request: Request,
    auth_ctx: tuple[AdminUser, AuthenticatedTokenPayload] = Depends(get_authenticated_admin_record),
    db: Session = Depends(get_db),
) -> TwoFactorStartResponse:
    """Create a pending 2FA challenge after Step-1 password login succeeds."""
    admin, token_payload = auth_ctx

    # Expire/cancel any older pending challenges for this admin
    existing_pending = db.scalars(
        select(Admin2faChallenge).where(
            Admin2faChallenge.admin_user_id == admin.id,
            Admin2faChallenge.status == "pending",
        )
    ).all()
    for ch in existing_pending:
        ch.status = "cancelled"
        db.add(ch)

    expires_at = datetime.now(timezone.utc) + timedelta(seconds=TWO_FACTOR_TTL_SECONDS)
    challenge = Admin2faChallenge(
        admin_user_id=admin.id,
        step1_session_id=token_payload.session_id,
        status="pending",
        expires_at=expires_at,
    )
    db.add(challenge)
    db.commit()
    db.refresh(challenge)

    _record_audit_event(
        db,
        event_type="2fa_challenge_started",
        request=request,
        admin_user_id=admin.id,
        email=admin.email,
        details=f"2FA challenge {challenge.id} initiated.",
    )

    return TwoFactorStartResponse(
        challenge_id=challenge.id,
        email=admin.email,
        expires_in_seconds=TWO_FACTOR_TTL_SECONDS,
    )


@router.post("/2fa/complete", response_model=VerifySessionResponse)
def complete_two_factor_challenge(
    payload: TwoFactorCompleteRequest,
    request: Request,
    auth_ctx: tuple[AdminUser, AuthenticatedTokenPayload] = Depends(get_authenticated_admin_record),
    db: Session = Depends(get_db),
) -> VerifySessionResponse:
    """Complete Email OTP 2FA and mark the current Supabase session_id as verified."""
    admin, token_payload = auth_ctx

    if token_payload.session_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "invalid_session",
                "message": "Authentication session identifier is missing.",
            },
        )

    if "otp" not in token_payload.amr_methods:
        _record_audit_event(
            db,
            event_type="2fa_rejected",
            request=request,
            admin_user_id=admin.id,
            email=admin.email,
            details=f"Token amr={list(token_payload.amr_methods)} lacks otp verification.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "otp_verification_required",
                "message": "Please verify the 6-digit email code before completing login.",
            },
        )

    challenge = db.get(Admin2faChallenge, payload.challenge_id)
    if challenge is None or challenge.admin_user_id != admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "invalid_2fa_challenge",
                "message": "Two-factor verification challenge not found. Please sign in again.",
            },
        )

    now = datetime.now(timezone.utc)
    if challenge.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "invalid_2fa_challenge",
                "message": "This verification challenge is no longer active. Please sign in again.",
            },
        )

    if as_utc(challenge.expires_at) <= now:
        challenge.status = "expired"
        db.add(challenge)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "two_factor_expired",
                "message": "Your verification session expired. Please sign in again.",
            },
        )

    challenge.status = "verified"
    challenge.verified_at = now
    db.add(challenge)

    verified_session = db.get(AdminVerifiedSession, token_payload.session_id)
    if verified_session is None:
        verified_session = AdminVerifiedSession(
            session_id=token_payload.session_id,
            admin_user_id=admin.id,
            challenge_id=challenge.id,
            verified_at=now,
        )
    else:
        verified_session.challenge_id = challenge.id
        verified_session.verified_at = now
        verified_session.revoked_at = None
    db.add(verified_session)

    admin.last_login_at = now
    db.add(admin)
    db.commit()
    db.refresh(admin)

    _record_audit_event(
        db,
        event_type="login_verified",
        request=request,
        admin_user_id=admin.id,
        email=admin.email,
        details=f"2FA OTP verified for session {token_payload.session_id}.",
    )

    return VerifySessionResponse(verified=True, admin=AdminUserOut.model_validate(admin))


@router.get("/me", response_model=AdminUserOut)
def get_me(admin: AdminUser = Depends(get_current_admin)) -> AdminUser:
    """Return the currently authenticated & 2FA-verified BakeBridge administrator."""
    return admin


@router.post("/verify-session", response_model=VerifySessionResponse)
def verify_session(
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> VerifySessionResponse:
    """Verify an already 2FA-verified Supabase session and refresh last login timestamp."""
    admin.last_login_at = datetime.now(timezone.utc)
    db.add(admin)
    db.commit()
    db.refresh(admin)

    _record_audit_event(
        db,
        event_type="login_verified",
        request=request,
        admin_user_id=admin.id,
        email=admin.email,
        details="Administrator session verified.",
    )
    return VerifySessionResponse(verified=True, admin=AdminUserOut.model_validate(admin))


@router.post("/logout", response_model=LogoutResponse)
def logout(
    request: Request,
    auth_ctx: tuple[AdminUser, AuthenticatedTokenPayload] = Depends(get_authenticated_admin_record),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    """Revoke the verified session and cancel any pending 2FA challenges."""
    admin, token_payload = auth_ctx
    now = datetime.now(timezone.utc)

    if token_payload.session_id is not None:
        verified_session = db.get(AdminVerifiedSession, token_payload.session_id)
        if verified_session is not None and verified_session.revoked_at is None:
            verified_session.revoked_at = now
            db.add(verified_session)

        pending_for_session = db.scalars(
            select(Admin2faChallenge).where(
                Admin2faChallenge.admin_user_id == admin.id,
                Admin2faChallenge.step1_session_id == token_payload.session_id,
                Admin2faChallenge.status == "pending",
            )
        ).all()
        for ch in pending_for_session:
            ch.status = "cancelled"
            db.add(ch)

        db.commit()

    _record_audit_event(
        db,
        event_type="logout",
        request=request,
        admin_user_id=admin.id,
        email=admin.email,
        details="Administrator signed out.",
    )
    return LogoutResponse(status="logged_out")
