from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)


def _send_wa_event(phone: str, msg_id: str, msg_body: dict):
    payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "contacts": [{"profile": {"name": "Test Customer"}}],
                            "messages": [{"from": phone, "id": msg_id, **msg_body}],
                        }
                    }
                ]
            }
        ]
    }
    return client.post("/webhook", json=payload)


def test_full_normal_order_flow(monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_app_secret", "")
    monkeypatch.setattr(settings, "whatsapp_access_token", "")
    phone = "919876543210"

    # 1. Greeting -> Main Menu
    assert _send_wa_event(phone, "wamid.1", {"type": "text", "text": {"body": "Hi"}}).status_code == 200
    # 2. Duplicate message ID should be ignored cleanly
    assert _send_wa_event(phone, "wamid.1", {"type": "text", "text": {"body": "Hi"}}).status_code == 200
    # 3. Browse Products
    assert _send_wa_event(
        phone, "wamid.2", {"type": "interactive", "interactive": {"type": "list_reply", "list_reply": {"id": "menu_browse"}}}
    ).status_code == 200
    # 4. Select Product 1
    assert _send_wa_event(
        phone, "wamid.3", {"type": "interactive", "interactive": {"type": "list_reply", "list_reply": {"id": "prod_1"}}}
    ).status_code == 200
    # 5. Enter Quantity
    assert _send_wa_event(phone, "wamid.4", {"type": "text", "text": {"body": "2"}}).status_code == 200
    # 6. Select Pickup
    assert _send_wa_event(
        phone, "wamid.5", {"type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": "checkout_pickup"}}}
    ).status_code == 200
    # 7. Enter Pickup Time
    assert _send_wa_event(phone, "wamid.6", {"type": "text", "text": {"body": "Tomorrow 5 PM"}}).status_code == 200
    # 8. Confirm Order
    assert _send_wa_event(
        phone, "wamid.7", {"type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": "confirm_order"}}}
    ).status_code == 200
