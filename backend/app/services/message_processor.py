import json
from datetime import datetime
from sqlalchemy.orm import Session

from app.models.conversation import Customer, MessageLog, WebhookEvent
from app.services.conversation_flow import ConversationFlow


class MessageProcessor:
    """Processes incoming Meta WhatsApp webhook payloads with deduplication."""

    def __init__(self, db: Session):
        self.db = db
        self.flow = ConversationFlow(db)

    def _is_duplicate_event(self, event_key: str, event_type: str) -> bool:
        existing = self.db.query(WebhookEvent).filter(WebhookEvent.event_key == event_key).first()
        if existing:
            return True
        self.db.add(WebhookEvent(event_key=event_key, event_type=event_type))
        self.db.commit()
        return False

    def _touch_customer(self, phone: str, name: str) -> None:
        customer = self.db.query(Customer).filter(Customer.whatsapp_number == phone).first()
        now = datetime.utcnow()
        if not customer:
            customer = Customer(whatsapp_number=phone, name=name or None, last_incoming_message_at=now)
            self.db.add(customer)
        else:
            if name and not customer.name:
                customer.name = name
            customer.last_incoming_message_at = now
        self.db.commit()

    async def process_webhook_payload(self, body: dict) -> None:
        for entry in body.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})

                # 1. Handle delivery/read/failed status updates (do NOT treat as customer messages)
                for status_obj in value.get("statuses", []):
                    wa_id = status_obj.get("id")
                    new_status = status_obj.get("status")
                    if wa_id and new_status:
                        msg_log = self.db.query(MessageLog).filter(MessageLog.whatsapp_message_id == wa_id).first()
                        if msg_log:
                            msg_log.status = new_status
                            self.db.commit()

                # 2. Handle incoming customer messages
                contacts = value.get("contacts", [])
                sender_name = contacts[0].get("profile", {}).get("name", "") if contacts else ""
                for message in value.get("messages", []):
                    wa_msg_id = message.get("id")
                    sender_phone = message.get("from", "")
                    if not sender_phone or not wa_msg_id:
                        continue
                    if self._is_duplicate_event(wa_msg_id, "message"):
                        continue

                    self._touch_customer(sender_phone, sender_name)
                    self.db.add(
                        MessageLog(
                            whatsapp_message_id=wa_msg_id,
                            whatsapp_number=sender_phone,
                            direction="inbound",
                            message_type=message.get("type", "unknown"),
                            payload_json=json.dumps(message),
                            status="received",
                        )
                    )
                    self.db.commit()
                    await self.flow.handle_message(sender_phone, sender_name, message)
