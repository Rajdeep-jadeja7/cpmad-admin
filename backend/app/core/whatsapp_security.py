import hashlib
import hmac

from fastapi import Depends, Header, HTTPException, status

from app.core.config import Settings, get_settings


def verify_webhook_signature(raw_body: bytes, signature_header: str | None, app_secret: str) -> bool:
    """Validate Meta X-Hub-Signature-256 against the raw request body using constant-time comparison."""
    if not app_secret:
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False

    expected_sig = hmac.new(
        key=app_secret.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha256,
    ).hexdigest()
    received_sig = signature_header.split("sha256=", 1)[1].strip()
    return hmac.compare_digest(expected_sig, received_sig)


def require_internal_api_key(
    x_internal_api_key: str | None = Header(default=None, alias="X-Internal-API-Key"),
    settings: Settings = Depends(get_settings),
) -> None:
    """Require a valid X-Internal-API-Key header for server-to-server internal endpoints.

    Fails closed when INTERNAL_API_KEY is not configured so internal endpoints
    cannot be accidentally exposed without authentication.
    """
    expected_key = (settings.internal_api_key or "").strip()
    if not expected_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Internal API authentication is not configured.",
        )
    if not x_internal_api_key or not hmac.compare_digest(x_internal_api_key, expected_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing internal API key.",
        )
