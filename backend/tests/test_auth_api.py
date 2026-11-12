from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.db.session import Base, get_db
from app.main import create_app
from app.models.admin_user import AdminAuditLog, AdminUser

TEST_JWT_SECRET = "test-super-secret-jwt-key-with-at-least-32-bytes"
TEST_SUPABASE_URL = "https://exampleproject.supabase.co"


def make_test_settings() -> Settings:
    return Settings(
        environment="test",
        database_url="sqlite:///:memory:",
        supabase_url=TEST_SUPABASE_URL,
        supabase_jwt_secret=TEST_JWT_SECRET,
        supabase_jwt_audience="authenticated",
        cors_origins=["https://admin.bakebridge.shop", "http://localhost:8080"],
    )


def create_supabase_token(
    *,
    user_id: str,
    email: str,
    role: str = "authenticated",
    session_id: str | None = None,
    amr_method: str = "password",
    expires_delta: timedelta = timedelta(minutes=30),
    secret: str = TEST_JWT_SECRET,
    issuer: str = f"{TEST_SUPABASE_URL}/auth/v1",
    audience: str = "authenticated",
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "aud": audience,
        "iss": issuer,
        "session_id": session_id or str(uuid4()),
        "amr": [{"method": amr_method, "timestamp": int(now.timestamp())}],
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


@pytest.fixture()
def test_context():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    Base.metadata.create_all(bind=engine)

    settings = make_test_settings()
    app = create_app(settings_override=settings)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings

    client = TestClient(app)
    yield client, TestingSessionLocal

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_health_check(test_context):
    client, _ = test_context
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_protected_routes_require_bearer_token(test_context):
    client, _ = test_context
    for path in ["/api/v1/auth/me", "/api/v1/dashboard/summary"]:
        resp = client.get(path)
        assert resp.status_code == 401
        assert resp.json()["detail"]["code"] == "not_authenticated"


def test_expired_jwt_rejected(test_context):
    client, _ = test_context
    token = create_supabase_token(
        user_id=str(uuid4()),
        email="admin@bakebridge.shop",
        expires_delta=timedelta(minutes=-5),
    )
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401
    assert resp.json()["detail"]["code"] == "token_expired"


def test_invalid_signature_rejected(test_context):
    client, _ = test_context
    token = create_supabase_token(
        user_id=str(uuid4()),
        email="admin@bakebridge.shop",
        secret="wrong-secret-key-that-should-fail-verification",
    )
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401
    assert resp.json()["detail"]["code"] == "invalid_token"


def test_authenticated_non_admin_user_denied(test_context):
    client, SessionLocal = test_context
    user_id = uuid4()
    token = create_supabase_token(user_id=str(user_id), email="customer@example.com")

    resp = client.post(
        "/api/v1/auth/2fa/start",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "admin_access_required"

    with SessionLocal() as db:
        logs = db.scalars(select(AdminAuditLog)).all()
        assert len(logs) == 1
        assert logs[0].event_type == "access_denied"
        assert logs[0].email == "customer@example.com"


def test_inactive_admin_denied(test_context):
    client, SessionLocal = test_context
    admin_id = uuid4()
    with SessionLocal() as db:
        db.add(
            AdminUser(
                id=admin_id,
                email="disabled@bakebridge.shop",
                full_name="Disabled Admin",
                role="admin",
                is_active=False,
            )
        )
        db.commit()

    token = create_supabase_token(user_id=str(admin_id), email="disabled@bakebridge.shop")
    resp = client.post("/api/v1/auth/2fa/start", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "admin_account_disabled"


def test_two_factor_enforced_before_dashboard_and_revoked_on_logout(test_context):
    client, SessionLocal = test_context
    admin_id = uuid4()
    with SessionLocal() as db:
        db.add(
            AdminUser(
                id=admin_id,
                email="owner@bakebridge.shop",
                full_name="BakeBridge Owner",
                role="super_admin",
                is_active=True,
            )
        )
        db.commit()

    step1_token = create_supabase_token(
        user_id=str(admin_id),
        email="owner@bakebridge.shop",
        session_id=str(uuid4()),
        amr_method="password",
    )
    step1_headers = {"Authorization": f"Bearer {step1_token}"}

    # 1. Start 2FA challenge after password login
    start_resp = client.post("/api/v1/auth/2fa/start", headers=step1_headers)
    assert start_resp.status_code == 200
    challenge_id = start_resp.json()["challenge_id"]

    # 2. Step-1 JWT alone CANNOT access /me or /dashboard/summary
    blocked_me = client.get("/api/v1/auth/me", headers=step1_headers)
    assert blocked_me.status_code == 403
    assert blocked_me.json()["detail"]["code"] == "two_factor_required"
    assert blocked_me.json()["detail"]["challenge_id"] == challenge_id

    blocked_dash = client.get("/api/v1/dashboard/summary", headers=step1_headers)
    assert blocked_dash.status_code == 403
    assert blocked_dash.json()["detail"]["code"] == "two_factor_required"

    # 3. Step-1 JWT (amr=password) CANNOT spoof /2fa/complete
    spoof_resp = client.post(
        "/api/v1/auth/2fa/complete",
        headers=step1_headers,
        json={"challenge_id": challenge_id},
    )
    assert spoof_resp.status_code == 403
    assert spoof_resp.json()["detail"]["code"] == "otp_verification_required"

    # 4. Step-2 OTP JWT (amr=otp) completes 2FA and unlocks protected routes
    step2_token = create_supabase_token(
        user_id=str(admin_id),
        email="owner@bakebridge.shop",
        session_id=str(uuid4()),
        amr_method="otp",
    )
    step2_headers = {"Authorization": f"Bearer {step2_token}"}

    complete_resp = client.post(
        "/api/v1/auth/2fa/complete",
        headers=step2_headers,
        json={"challenge_id": challenge_id},
    )
    assert complete_resp.status_code == 200
    complete_data = complete_resp.json()
    assert complete_data["verified"] is True
    assert complete_data["admin"]["email"] == "owner@bakebridge.shop"
    assert complete_data["admin"]["last_login_at"] is not None

    me_resp = client.get("/api/v1/auth/me", headers=step2_headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["role"] == "super_admin"

    dash_resp = client.get("/api/v1/dashboard/summary", headers=step2_headers)
    assert dash_resp.status_code == 200
    assert len(dash_resp.json()["modules"]) == 4

    # 5. Logout revokes session_id immediately
    logout_resp = client.post("/api/v1/auth/logout", headers=step2_headers)
    assert logout_resp.status_code == 200
    assert logout_resp.json()["status"] == "logged_out"

    reused_resp = client.get("/api/v1/auth/me", headers=step2_headers)
    assert reused_resp.status_code == 401
    assert reused_resp.json()["detail"]["code"] == "session_revoked"

    with SessionLocal() as db:
        events = [
            row.event_type
            for row in db.scalars(select(AdminAuditLog).order_by(AdminAuditLog.created_at)).all()
        ]
        assert events == ["2fa_challenge_started", "2fa_rejected", "login_verified", "logout"]


def test_cors_allows_configured_origin_and_blocks_unknown_origin(test_context):
    client, _ = test_context

    allowed = client.options(
        "/api/v1/auth/me",
        headers={
            "Origin": "https://admin.bakebridge.shop",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "https://admin.bakebridge.shop"

    disallowed = client.options(
        "/api/v1/auth/me",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert disallowed.headers.get("access-control-allow-origin") is None
