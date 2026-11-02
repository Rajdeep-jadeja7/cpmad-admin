"""Secure CLI script to provision a BakeBridge administrator in Supabase Auth and admin_users.

Usage:
    python scripts/provision_admin.py --email admin@bakebridge.shop --full-name "BakeBridge Admin" --role super_admin
"""

import argparse
import getpass
import sys
from pathlib import Path
from uuid import UUID

import httpx
from sqlalchemy import select

# Ensure backend root is on sys.path when executed as a script
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.models.admin_user import AdminUser


def _supabase_headers(service_role_key: str) -> dict[str, str]:
    headers = {
        "apikey": service_role_key,
        "Content-Type": "application/json",
    }
    # Legacy service_role keys are JWTs and also use Authorization Bearer;
    # modern sb_secret_ keys authenticate via the apikey header only.
    if not service_role_key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {service_role_key}"
    return headers


def check_public_signup_disabled(supabase_url: str, service_role_key: str) -> bool | None:
    """Inspect Supabase Auth /settings endpoint to verify disable_signup is true."""
    url = f"{supabase_url.rstrip('/')}/auth/v1/settings"
    try:
        response = httpx.get(url, headers=_supabase_headers(service_role_key), timeout=15.0)
        if response.status_code == 200:
            data = response.json()
            return bool(data.get("disable_signup", False))
    except Exception:
        return None
    return None


def find_supabase_user_by_email(
    client: httpx.Client,
    supabase_url: str,
    headers: dict[str, str],
    email: str,
) -> dict | None:
    page = 1
    while True:
        resp = client.get(
            f"{supabase_url.rstrip('/')}/auth/v1/admin/users",
            headers=headers,
            params={"page": page, "per_page": 200},
        )
        resp.raise_for_status()
        payload = resp.json()
        users = payload.get("users", [])
        for user in users:
            if str(user.get("email", "")).strip().lower() == email:
                return user
        if len(users) < 200:
            return None
        page += 1


def create_or_update_supabase_admin(
    *,
    supabase_url: str,
    service_role_key: str,
    email: str,
    password: str | None,
    full_name: str,
    role: str,
) -> UUID:
    headers = _supabase_headers(service_role_key)
    with httpx.Client(timeout=20.0) as client:
        existing = find_supabase_user_by_email(client, supabase_url, headers, email)
        if existing:
            user_id = existing["id"]
            update_payload: dict = {
                "email_confirm": True,
                "app_metadata": {"role": role, "is_admin": True},
                "user_metadata": {"full_name": full_name},
            }
            if password:
                update_payload["password"] = password
            resp = client.put(
                f"{supabase_url.rstrip('/')}/auth/v1/admin/users/{user_id}",
                headers=headers,
                json=update_payload,
            )
            resp.raise_for_status()
            return UUID(str(user_id))

        if not password:
            raise RuntimeError("Password is required when creating a new Supabase administrator.")

        resp = client.post(
            f"{supabase_url.rstrip('/')}/auth/v1/admin/users",
            headers=headers,
            json={
                "email": email,
                "password": password,
                "email_confirm": True,
                "app_metadata": {"role": role, "is_admin": True},
                "user_metadata": {"full_name": full_name},
            },
        )
        resp.raise_for_status()
        created = resp.json()
        user_obj = created.get("user", created)
        return UUID(str(user_obj["id"]))


def upsert_admin_db_record(
    *,
    user_id: UUID,
    email: str,
    full_name: str,
    role: str,
    is_active: bool = True,
) -> None:
    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        admin = db.get(AdminUser, user_id)
        if admin is None:
            admin = db.scalar(select(AdminUser).where(AdminUser.email == email))
        if admin is None:
            admin = AdminUser(
                id=user_id,
                email=email,
                full_name=full_name,
                role=role,
                is_active=is_active,
            )
            db.add(admin)
        else:
            admin.id = user_id
            admin.email = email
            admin.full_name = full_name
            admin.role = role
            admin.is_active = is_active
        db.commit()


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision a BakeBridge administrator account.")
    parser.add_argument("--email", required=True, help="Administrator email address.")
    parser.add_argument("--full-name", required=True, help="Administrator display name.")
    parser.add_argument(
        "--role",
        choices=["admin", "super_admin"],
        default="admin",
        help="Administrator role.",
    )
    parser.add_argument(
        "--skip-password",
        action="store_true",
        help="Update an existing Supabase user without changing their password.",
    )
    args = parser.parse_args()

    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_service_role_key:
        print("ERROR: SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be configured in backend/.env.", file=sys.stderr)
        return 1
    if not settings.database_url:
        print("ERROR: DATABASE_URL must be configured in backend/.env.", file=sys.stderr)
        return 1

    email = args.email.strip().lower()
    password: str | None = None
    if not args.skip_password:
        pw1 = getpass.getpass("Enter administrator password (min 12 chars recommended): ")
        pw2 = getpass.getpass("Confirm administrator password: ")
        if pw1 != pw2:
            print("ERROR: Passwords do not match.", file=sys.stderr)
            return 1
        if len(pw1) < 8:
            print("ERROR: Password must be at least 8 characters.", file=sys.stderr)
            return 1
        password = pw1

    signup_disabled = check_public_signup_disabled(
        settings.supabase_url,
        settings.supabase_service_role_key,
    )
    if signup_disabled is False:
        print(
            "WARNING: Public signups appear ENABLED in Supabase Auth! "
            "Disable 'Allow new users to sign up' in Supabase Dashboard -> Authentication -> Sign In / Providers.",
            file=sys.stderr,
        )
    elif signup_disabled is True:
        print("OK: Verified public signups are disabled in Supabase Auth.")

    user_id = create_or_update_supabase_admin(
        supabase_url=settings.supabase_url,
        service_role_key=settings.supabase_service_role_key,
        email=email,
        password=password,
        full_name=args.full_name.strip(),
        role=args.role,
    )
    upsert_admin_db_record(
        user_id=user_id,
        email=email,
        full_name=args.full_name.strip(),
        role=args.role,
    )
    print(f"SUCCESS: Provisioned administrator {email} (id={user_id}, role={args.role}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
