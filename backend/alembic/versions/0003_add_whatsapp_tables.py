"""Add WhatsApp automation tables

Revision ID: 0003_whatsapp_tables
Revises: 0002_admin_2fa
Create Date: 2026-12-21
"""

from alembic import op
import sqlalchemy as sa

revision = "0003_whatsapp_tables"
down_revision = "0002_admin_2fa"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("whatsapp_number", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=True),
        sa.Column("main_backend_customer_id", sa.String(length=64), nullable=True),
        sa.Column("last_incoming_message_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_customers_id", "customers", ["id"])
    op.create_index("ix_customers_whatsapp_number", "customers", ["whatsapp_number"], unique=True)

    op.create_table(
        "conversations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("whatsapp_number", sa.String(length=20), nullable=False),
        sa.Column("state", sa.String(length=50), nullable=False),
        sa.Column("context_json", sa.Text(), nullable=False),
        sa.Column("human_handoff", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_conversations_id", "conversations", ["id"])
    op.create_index("ix_conversations_whatsapp_number", "conversations", ["whatsapp_number"], unique=True)

    op.create_table(
        "messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("whatsapp_message_id", sa.String(length=128), nullable=True),
        sa.Column("whatsapp_number", sa.String(length=20), nullable=False),
        sa.Column("direction", sa.String(length=16), nullable=False),
        sa.Column("message_type", sa.String(length=32), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_messages_id", "messages", ["id"])
    op.create_index("ix_messages_whatsapp_message_id", "messages", ["whatsapp_message_id"], unique=True)
    op.create_index("ix_messages_whatsapp_number", "messages", ["whatsapp_number"])

    op.create_table(
        "webhook_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_key", sa.String(length=128), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("processed", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_webhook_events_id", "webhook_events", ["id"])
    op.create_index("ix_webhook_events_event_key", "webhook_events", ["event_key"], unique=True)

    op.create_table(
        "custom_cake_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("request_code", sa.String(length=32), nullable=False),
        sa.Column("whatsapp_number", sa.String(length=20), nullable=False),
        sa.Column("customer_name", sa.String(length=120), nullable=True),
        sa.Column("weight", sa.String(length=40), nullable=True),
        sa.Column("flavour", sa.String(length=80), nullable=True),
        sa.Column("shape", sa.String(length=60), nullable=True),
        sa.Column("occasion", sa.String(length=80), nullable=True),
        sa.Column("special_instructions", sa.Text(), nullable=True),
        sa.Column("required_date", sa.String(length=60), nullable=True),
        sa.Column("fulfilment_type", sa.String(length=20), nullable=True),
        sa.Column("quoted_price", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("main_backend_order_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_custom_cake_requests_id", "custom_cake_requests", ["id"])
    op.create_index("ix_custom_cake_requests_request_code", "custom_cake_requests", ["request_code"], unique=True)
    op.create_index("ix_custom_cake_requests_whatsapp_number", "custom_cake_requests", ["whatsapp_number"])

    op.create_table(
        "custom_cake_images",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("request_id", sa.Integer(), sa.ForeignKey("custom_cake_requests.id"), nullable=False),
        sa.Column("storage_path", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=64), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_custom_cake_images_id", "custom_cake_images", ["id"])
    op.create_index("ix_custom_cake_images_request_id", "custom_cake_images", ["request_id"])

    op.create_table(
        "support_tickets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("whatsapp_number", sa.String(length=20), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_support_tickets_id", "support_tickets", ["id"])
    op.create_index("ix_support_tickets_whatsapp_number", "support_tickets", ["whatsapp_number"])


def downgrade() -> None:
    op.drop_table("support_tickets")
    op.drop_table("custom_cake_images")
    op.drop_table("custom_cake_requests")
    op.drop_table("webhook_events")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("customers")
