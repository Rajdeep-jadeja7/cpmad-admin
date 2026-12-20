from datetime import datetime
from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import relationship

from app.database.database import Base


class CustomCakeRequest(Base):
    __tablename__ = "custom_cake_requests"

    id = Column(Integer, primary_key=True, index=True)
    request_code = Column(String(32), unique=True, nullable=False, index=True)
    whatsapp_number = Column(String(20), nullable=False, index=True)
    customer_name = Column(String(120), nullable=True)
    weight = Column(String(40), nullable=True)
    flavour = Column(String(80), nullable=True)
    shape = Column(String(60), nullable=True)
    occasion = Column(String(80), nullable=True)
    special_instructions = Column(Text, nullable=True)
    required_date = Column(String(60), nullable=True)
    fulfilment_type = Column(String(20), nullable=True)  # pickup | delivery
    quoted_price = Column(Numeric(10, 2), nullable=True)
    status = Column(String(40), nullable=False, default="IMAGE_PENDING")
    main_backend_order_id = Column(String(64), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    images = relationship("CustomCakeImage", back_populates="request", cascade="all, delete-orphan")


class CustomCakeImage(Base):
    __tablename__ = "custom_cake_images"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(Integer, ForeignKey("custom_cake_requests.id"), nullable=False, index=True)
    storage_path = Column(String(255), nullable=False)
    mime_type = Column(String(64), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    request = relationship("CustomCakeRequest", back_populates="images")


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id = Column(Integer, primary_key=True, index=True)
    whatsapp_number = Column(String(20), nullable=False, index=True)
    description = Column(Text, nullable=False)
    status = Column(String(32), nullable=False, default="OPEN")  # OPEN | RESOLVED
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
