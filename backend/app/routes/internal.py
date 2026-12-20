import json
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.conversation import Conversation
from app.models.custom_cake import CustomCakeRequest
from app.services.template_service import TemplateService
from app.services.whatsapp_client import WhatsAppClient

router = APIRouter(prefix="/internal/whatsapp", tags=["Internal Integration"])


class OrderStatusChangedPayload(BaseModel):
    whatsapp_number: str
    order_id: str
    new_status: str


class QuotationCreatedPayload(BaseModel):
    request_code: str
    quoted_price: float
    cake_summary: str = "Custom Cake"


@router.post("/order-status-changed")
async def notify_order_status_changed(payload: OrderStatusChangedPayload, db: Session = Depends(get_db)):
    """Called by the Main BakeBridge Backend when an admin updates an order status."""
    tpl_service = TemplateService(db)
    template_map = {
        "PREPARING": "order_preparing",
        "READY": "order_ready",
        "DISPATCHED": "order_dispatched",
        "COMPLETED": "order_delivered",
        "CANCELLED": "order_cancelled",
    }
    tpl_name = template_map.get(payload.new_status.upper(), "order_confirmation")
    fallback = f"Update on your BakeBridge order {payload.order_id}: Status is now {payload.new_status}."
    await tpl_service.send_notification(
        whatsapp_number=payload.whatsapp_number,
        template_name=tpl_name,
        variables=[payload.order_id, payload.new_status],
        fallback_text=fallback,
    )
    return {"status": "notified"}


@router.post("/quotation-created")
async def notify_quotation_created(payload: QuotationCreatedPayload, db: Session = Depends(get_db)):
    """Called when an admin enters a quotation for a custom cake request."""
    req = db.query(CustomCakeRequest).filter(CustomCakeRequest.request_code == payload.request_code).first()
    if not req:
        raise HTTPException(status_code=404, detail="Custom cake request not found")

    req.quoted_price = payload.quoted_price
    req.status = "AWAITING_CUSTOMER_APPROVAL"

    conv = db.query(Conversation).filter(Conversation.whatsapp_number == req.whatsapp_number).first()
    if conv:
        conv.state = "CUSTOM_CAKE_APPROVAL_PENDING"
        conv.context_json = json.dumps({"request_code": req.request_code})
    db.commit()

    wa = WhatsAppClient(db)
    body = (
        f"Hello! Your custom cake quotation is ready.\n\n"
        f"Request ID: {req.request_code}\n"
        f"Details: {payload.cake_summary}\n"
        f"Quoted Price: ₹{payload.quoted_price:.2f}\n\n"
        "Would you like to accept this quotation?"
    )
    await wa.send_buttons(
        to=req.whatsapp_number,
        body=body,
        buttons=[("accept_quote", "Accept"), ("reject_quote", "Reject")],
    )
    return {"status": "quotation_sent"}
