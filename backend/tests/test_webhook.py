import hashlib
import hmac
import json
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)


def test_webhook_verify_success():
    resp = client.get(
        "/webhook",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": settings.whatsapp_verify_token,
            "hub.challenge": "123456",
        },
    )
    assert resp.status_code == 200
    assert resp.text == "123456"


def test_webhook_verify_invalid_token():
    resp = client.get(
        "/webhook",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong_token",
            "hub.challenge": "123456",
        },
    )
    assert resp.status_code == 403


def test_webhook_signature_validation(monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_app_secret", "test_secret")
    body = json.dumps({"entry": []}).encode("utf-8")

    # Invalid signature
    resp_bad = client.post("/webhook", content=body, headers={"X-Hub-Signature-256": "sha256=invalid"})
    assert resp_bad.status_code == 403

    # Valid signature
    sig = hmac.new(b"test_secret", body, hashlib.sha256).hexdigest()
    resp_good = client.post("/webhook", content=body, headers={"X-Hub-Signature-256": f"sha256={sig}"})
    assert resp_good.status_code == 200


def test_webhook_malformed_json(monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_app_secret", "")
    resp = client.post("/webhook", content=b"not-json")
    assert resp.status_code == 400
