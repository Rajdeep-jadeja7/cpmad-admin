"""Create admin_users and admin_audit_logs tables with RLS and Supabase role hardening

Revision ID: 0001_admin_auth
Revises:
Create Date: 2026-12-20 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0001_admin_auth"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "admin_users",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="admin"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('admin', 'super_admin')", name="ck_admin_users_role"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_admin_users_email"), "admin_users", ["email"], unique=True)

    op.create_table(
        "admin_audit_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("admin_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["admin_user_id"], ["admin_users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_admin_audit_logs_admin_user_id"),
        "admin_audit_logs",
        ["admin_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_admin_audit_logs_email"),
        "admin_audit_logs",
        ["email"],
        unique=False,
    )
    op.create_index(
        op.f("ix_admin_audit_logs_event_type"),
        "admin_audit_logs",
        ["event_type"],
        unique=False,
    )

    # Enable Row Level Security (RLS) on both tables
    op.execute("ALTER TABLE public.admin_users ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.admin_users FORCE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.admin_audit_logs ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.admin_audit_logs FORCE ROW LEVEL SECURITY;")

    # Harden Supabase PostgREST roles (anon and authenticated) when present
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                REVOKE ALL ON TABLE public.admin_users FROM anon;
                REVOKE ALL ON TABLE public.admin_audit_logs FROM anon;
            END IF;

            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                REVOKE ALL ON TABLE public.admin_users FROM authenticated;
                REVOKE ALL ON TABLE public.admin_audit_logs FROM authenticated;
                GRANT SELECT ON TABLE public.admin_users TO authenticated;
            END IF;

            IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'auth') THEN
                DROP POLICY IF EXISTS admin_users_self_select ON public.admin_users;
                CREATE POLICY admin_users_self_select
                    ON public.admin_users
                    FOR SELECT
                    TO authenticated
                    USING (auth.uid() = id AND is_active = true);
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'auth') THEN
                DROP POLICY IF EXISTS admin_users_self_select ON public.admin_users;
            END IF;
        END
        $$;
        """
    )
    op.drop_index(op.f("ix_admin_audit_logs_event_type"), table_name="admin_audit_logs")
    op.drop_index(op.f("ix_admin_audit_logs_email"), table_name="admin_audit_logs")
    op.drop_index(op.f("ix_admin_audit_logs_admin_user_id"), table_name="admin_audit_logs")
    op.drop_table("admin_audit_logs")
    op.drop_index(op.f("ix_admin_users_email"), table_name="admin_users")
    op.drop_table("admin_users")
