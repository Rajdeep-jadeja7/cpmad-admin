import json
import logging
import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models.conversation import MessageLog

logger = logging.getLogger("bakebridge.whatsapp_client")


class WhatsAppClient:
    """Reusable client for sending messages via Meta's WhatsApp Business Cloud API."""

    def __init__(self, db: Session | None = None):
        self.db = db

    def _log_outbound(self, to: str, msg_type: str, payload: dict, wa_message_id: str | None, status: str) -> None:
        if not self.db:
            return
        log = MessageLog(
            whatsapp_message_id=wa_message_id,
            whatsapp_number=to,
            direction="outbound",
            message_type=msg_type,
            payload_json=json.dumps(payload),
            status=status,
        )
        self.db.add(log)
        self.db.commit()

    async def send_payload(self, to: str, msg_type: str, payload: dict) -> str | None:
        """Send a raw message payload to Meta Graph API and return the WhatsApp message ID."""
        if not settings.whatsapp_access_token or not settings.whatsapp_phone_number_id:
            logger.info("WhatsApp credentials not configured. Simulated outbound to %s: %s", to, msg_type)
            self._log_outbound(to, msg_type, payload, None, "simulated")
            return None

        url = (
            f"https://graph.facebook.com/{settings.whatsapp_api_version}/"
            f"{settings.whatsapp_phone_number_id}/messages"
        )
        headers = {
            "Authorization": f"Bearer {settings.whatsapp_access_token}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            if resp.status_code >= 400:
                logger.error("WhatsApp API error %s: %s", resp.status_code, resp.text)
                self._log_outbound(to, msg_type, payload, None, "failed")
                return None

            data = resp.json()
            wa_id = data.get("messages", [{}])[0].get("id")
            self._log_outbound(to, msg_type, payload, wa_id, "sent")
            return wa_id

    async def send_text(self, to: str, body: str) -> str | None:
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": body},
        }
        return await self.send_payload(to, "text", payload)

    async def send_buttons(self, to: str, body: str, buttons: list[tuple[str, str]], header: str | None = None) -> str | None:
        """Send up to 3 interactive reply buttons: [(id, title), ...]."""
        interactive: dict = {
            "type": "button",
            "body": {"text": body},
            "action": {
                "buttons": [
                    {"type": "reply", "reply": {"id": btn_id, "title": title[:20]}}
                    for btn_id, title in buttons[:3]
                ]
            },
        }
        if header:
            interactive["header"] = {"type": "text", "text": header[:60]}
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "interactive",
            "interactive": interactive,
        }
        return await self.send_payload(to, "interactive", payload)

    async def send_list(
        self,
        to: str,
        body: str,
        button_label: str,
        sections: list[dict],
        header: str | None = None,
    ) -> str | None:
        """Send an interactive list message."""
        interactive: dict = {
            "type": "list",
            "body": {"text": body},
            "action": {"button": button_label[:20], "sections": sections},
        }
        if header:
            interactive["header"] = {"type": "text", "text": header[:60]}
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "interactive",
            "interactive": interactive,
        }
        return await self.send_payload(to, "interactive", payload)

    async def send_template(self, to: str, template_name: str, language_code: str = "en", components: list[dict] | None = None) -> str | None:
        """Send an approved WhatsApp template message."""
        template_obj: dict = {
            "name": template_name,
            "language": {"code": language_code},
        }
        if components:
            template_obj["components"] = components
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": template_obj,
        }
        return await self.send_payload(to, "template", payload)

    async def send_image(self, to: str, image_url: str, caption: str | None = None) -> str | None:
        image_obj: dict = {"link": image_url}
        if caption:
            image_obj["caption"] = caption
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "image",
            "image": image_obj,
        }
        return await self.send_payload(to, "image", payload)
