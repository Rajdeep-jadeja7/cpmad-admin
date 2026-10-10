"""Add admin_2fa_challenges and admin_verified_sessions tables with RLS

Revision ID: 0002_admin_2fa
Revises: 0001_admin_auth
Create Date: 2026-12-20 01:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0002_admin_2fa"
down_revision: Union[str, None] = "0001_admin_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "admin_2fa_challenges",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("admin_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("step1_session_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'verified', 'expired', 'cancelled')",
            name="ck_admin_2fa_challenges_status",
        ),
        sa.ForeignKeyConstraint(["admin_user_id"], ["admin_users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_admin_2fa_challenges_admin_user_id"),
        "admin_2fa_challenges",
        ["admin_user_id"],
        unique=False,
    )

    op.create_table(
        "admin_verified_sessions",
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("admin_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("challenge_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "verified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["admin_user_id"], ["admin_users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["challenge_id"], ["admin_2fa_challenges.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("session_id"),
    )
    op.create_index(
        op.f("ix_admin_verified_sessions_admin_user_id"),
        "admin_verified_sessions",
        ["admin_user_id"],
        unique=False,
    )

    op.execute("ALTER TABLE public.admin_2fa_challenges ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.admin_2fa_challenges FORCE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.admin_verified_sessions ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.admin_verified_sessions FORCE ROW LEVEL SECURITY;")

    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                REVOKE ALL ON TABLE public.admin_2fa_challenges FROM anon;
                REVOKE ALL ON TABLE public.admin_verified_sessions FROM anon;
            END IF;

            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                REVOKE ALL ON TABLE public.admin_2fa_challenges FROM authenticated;
                REVOKE ALL ON TABLE public.admin_verified_sessions FROM authenticated;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_admin_verified_sessions_admin_user_id"), table_name="admin_verified_sessions")
    op.drop_table("admin_verified_sessions")
    op.drop_index(op.f("ix_admin_2fa_challenges_admin_user_id"), table_name="admin_2fa_challenges")
    op.drop_table("admin_2fa_challenges")
