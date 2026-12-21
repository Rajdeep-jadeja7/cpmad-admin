from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text

from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    whatsapp_number = Column(String(20), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=True)
    alternate_phone = Column(String(20), nullable=True)
    address = Column(Text, nullable=True)
    email = Column(String(150), nullable=True)
    main_backend_customer_id = Column(String(64), nullable=True)
    last_incoming_message_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    whatsapp_number = Column(String(20), unique=True, nullable=False, index=True)
    state = Column(String(50), nullable=False, default="WELCOME")
    context_json = Column(Text, nullable=False, default="{}")
    human_handoff = Column(Boolean, nullable=False, default=False)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class MessageLog(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    whatsapp_message_id = Column(String(128), unique=True, nullable=True, index=True)
    whatsapp_number = Column(String(20), nullable=False, index=True)
    direction = Column(String(16), nullable=False)
    message_type = Column(String(32), nullable=False)
    payload_json = Column(Text, nullable=False, default="{}")
    status = Column(String(32), nullable=False, default="received")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class WebhookEvent(Base):
    __tablename__ = "webhook_events"

    id = Column(Integer, primary_key=True, index=True)
    event_key = Column(String(128), unique=True, nullable=False, index=True)
    event_type = Column(String(32), nullable=False)
    processed = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
