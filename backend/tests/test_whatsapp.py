import hashlib
import hmac
import json
import os
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./test_whatsapp_suite.db"

from app.core.config import get_settings
from app.db.session import Base, get_engine, reset_db_engine
from app.main import create_app

get_settings.cache_clear()
reset_db_engine()
Base.metadata.create_all(bind=get_engine())
app = create_app()
client = TestClient(app)


def test_whatsapp_webhook_verify_success():
    settings = get_settings()
    resp = client.get(
        "/api/v1/whatsapp/webhook",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": settings.whatsapp_verify_token,
            "hub.challenge": "123456",
        },
    )
    assert resp.status_code == 200
    assert resp.text == "123456"


def test_whatsapp_webhook_verify_invalid_token():
    resp = client.get(
        "/api/v1/whatsapp/webhook",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong_token",
            "hub.challenge": "123456",
        },
    )
    assert resp.status_code == 403


def test_whatsapp_webhook_signature_validation(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "whatsapp_app_secret", "test_secret")
    body = json.dumps({"entry": []}).encode("utf-8")

    resp_bad = client.post(
        "/api/v1/whatsapp/webhook",
        content=body,
        headers={"X-Hub-Signature-256": "sha256=invalid"},
    )
    assert resp_bad.status_code == 403

    sig = hmac.new(b"test_secret", body, hashlib.sha256).hexdigest()
    resp_good = client.post(
        "/api/v1/whatsapp/webhook",
        content=body,
        headers={"X-Hub-Signature-256": f"sha256={sig}"},
    )
    assert resp_good.status_code == 200


def test_whatsapp_full_normal_order_flow(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "whatsapp_app_secret", "")
    monkeypatch.setattr(settings, "whatsapp_access_token", "")

    # Seed an active product in DB
    from app.db.session import get_session_factory
    from app.services.product_service import ProductService

    db = get_session_factory()()
    try:
        ps = ProductService(db)
        prod = ps.get_by_code("GK-TEST-01")
        if not prod:
            prod = ps.create_product(
                product_code="GK-TEST-01",
                name="Test Truffle",
                is_active=True,
                needs_review=False,
                variants=[{"weight": "500 GM", "price": 500.0}],
            )
        prod_id = prod.id
    finally:
        db.close()

    phone = "919876543210"

    def send_ev(msg_id: str, msg_body: dict):
        return client.post(
            "/api/v1/whatsapp/webhook",
            json={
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
            },
        )

    assert send_ev("wamid.101", {"type": "text", "text": {"body": "Hi"}}).status_code == 200
    assert send_ev("wamid.101", {"type": "text", "text": {"body": "Hi"}}).status_code == 200
    assert send_ev("wamid.102", {"type": "interactive", "interactive": {"type": "list_reply", "list_reply": {"id": "menu_browse"}}}).status_code == 200
    assert send_ev("wamid.103", {"type": "interactive", "interactive": {"type": "list_reply", "list_reply": {"id": f"prod_{prod_id}"}}}).status_code == 200
    assert send_ev("wamid.104", {"type": "text", "text": {"body": "2"}}).status_code == 200
    assert send_ev("wamid.105", {"type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": "checkout_pickup"}}}).status_code == 200
    assert send_ev("wamid.106", {"type": "text", "text": {"body": "Tomorrow 5 PM"}}).status_code == 200
    assert send_ev("wamid.107", {"type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": "confirm_order"}}}).status_code == 200
