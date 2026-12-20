from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.models.conversation import Customer
from app.services.whatsapp_client import WhatsAppClient

# Centralized registry of Meta-submitted template names and their approval status
TEMPLATE_REGISTRY: dict[str, dict] = {
    "order_confirmation": {"approved": True, "language": "en"},
    "order_ready": {"approved": True, "language": "en"},
    "order_preparing": {"approved": True, "language": "en"},
    "order_dispatched": {"approved": True, "language": "en"},
    "order_cancelled": {"approved": True, "language": "en"},
    "payment_received": {"approved": False, "language": "en"},
    "payment_pending": {"approved": False, "language": "en"},
    "order_modified": {"approved": False, "language": "en"},
    "pickup_reminder": {"approved": False, "language": "en"},
    "order_rescheduled": {"approved": False, "language": "en"},
    "refund_processed": {"approved": False, "language": "en"},
    "order_received": {"approved": False, "language": "en"},
    "item_unavailable": {"approved": False, "language": "en"},
    "alternative_item_available": {"approved": False, "language": "en"},
    "replacement_confirmed": {"approved": False, "language": "en"},
    "order_delay_notice": {"approved": False, "language": "en"},
    "delivery_attempt_failed": {"approved": False, "language": "en"},
    "address_clarification": {"approved": False, "language": "en"},
    "cake_design_approval": {"approved": True, "language": "en"},
    "order_on_hold": {"approved": False, "language": "en"},
    "order_delivered": {"approved": True, "language": "en"},
    "customer_feedback_request": {"approved": False, "language": "en"},
}


class TemplateService:
    """Manages WhatsApp message templates and 24-hour customer service window rules."""

    def __init__(self, db: Session):
        self.db = db
        self.client = WhatsAppClient(db)

    def is_service_window_open(self, whatsapp_number: str) -> bool:
        """Return True if the customer messaged within the last 24 hours."""
        customer = self.db.query(Customer).filter(Customer.whatsapp_number == whatsapp_number).first()
        if not customer or not customer.last_incoming_message_at:
            return False
        return (datetime.utcnow() - customer.last_incoming_message_at) < timedelta(hours=24)

    async def send_notification(
        self,
        whatsapp_number: str,
        template_name: str,
        variables: list[str],
        fallback_text: str,
    ) -> str | None:
        """Send free-form text if the 24h window is open; otherwise use an approved template."""
        if self.is_service_window_open(whatsapp_number):
            return await self.client.send_text(whatsapp_number, fallback_text)

        meta = TEMPLATE_REGISTRY.get(template_name)
        if not meta or not meta.get("approved"):
            raise ValueError(f"Template '{template_name}' is not approved or not registered.")

        components = (
            [{"type": "body", "parameters": [{"type": "text", "text": str(v)} for v in variables]}]
            if variables
            else None
        )
        return await self.client.send_template(
            to=whatsapp_number,
            template_name=template_name,
            language_code=meta.get("language", "en"),
            components=components,
        )
