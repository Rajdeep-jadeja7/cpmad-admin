import hashlib
import hmac


def verify_webhook_signature(raw_body: bytes, signature_header: str | None, app_secret: str) -> bool:
    """Validate Meta X-Hub-Signature-256 against the raw request body using constant-time comparison."""
    if not app_secret:
        # If app_secret is not configured (e.g. local dev without secret), skip signature check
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
