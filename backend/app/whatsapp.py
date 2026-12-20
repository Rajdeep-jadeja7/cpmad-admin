import logging
from decimal import Decimal
import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Order, OrderItem, Product, User

logger = logging.getLogger("bakebridge.whatsapp")

# Simple in-memory conversation state per customer phone number
user_sessions: dict[str, dict] = {}


async def send_whatsapp_payload(payload: dict) -> None:
    """Send a message payload to Meta's WhatsApp Cloud API."""
    if not settings.whatsapp_access_token or not settings.whatsapp_phone_number_id:
        logger.info("WhatsApp credentials not configured. Outgoing payload: %s", payload)
        return

    url = (
        f"https://graph.facebook.com/{settings.whatsapp_api_version}/"
        f"{settings.whatsapp_phone_number_id}/messages"
    )
    headers = {
        "Authorization": f"Bearer {settings.whatsapp_access_token}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(url, json=payload, headers=headers)
        if response.status_code >= 400:
            logger.error("WhatsApp API error %s: %s", response.status_code, response.text)


async def send_text(to: str, body: str) -> None:
    await send_whatsapp_payload({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": body},
    })


async def send_main_menu(to: str) -> None:
    await send_whatsapp_payload({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "header": {"type": "text", "text": "Welcome to BakeBridge!"},
            "body": {"text": "How can we help you today? Tap an option below:"},
            "action": {
                "buttons": [
                    {"type": "reply", "reply": {"id": "browse_cakes", "title": "Order a Cake"}},
                    {"type": "reply", "reply": {"id": "track_order", "title": "Track My Order"}},
                    {"type": "reply", "reply": {"id": "contact_bakery", "title": "Contact Us"}},
                ]
            },
        },
    })


async def send_cake_list(to: str, products: list[Product]) -> None:
    if not products:
        await send_text(to, "Sorry, no cakes are available right now. Please check back soon!")
        return

    rows = [
        {
            "id": f"cake_{p.id}",
            "title": p.name[:24],
            "description": f"{p.weight} - Rs. {p.price}",
        }
        for p in products[:10]
    ]

    await send_whatsapp_payload({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "header": {"type": "text", "text": "Our Fresh Cakes"},
            "body": {"text": "Choose a cake from our menu to start your booking:"},
            "action": {
                "button": "View Cakes",
                "sections": [{"title": "Available Cakes", "rows": rows}],
            },
        },
    })


def _get_or_create_customer(db: Session, phone: str, name: str) -> User:
    user = db.query(User).filter(User.phone == phone).first()
    if not user:
        user = User(name=name or f"Customer {phone[-4:]}", phone=phone, role="customer")
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


async def handle_incoming_message(
    db: Session, sender_phone: str, sender_name: str, message: dict
) -> None:
    """Process an incoming WhatsApp text or interactive button/list reply."""
    msg_type = message.get("type")
    session = user_sessions.get(sender_phone, {})

    if msg_type == "interactive":
        interactive = message.get("interactive", {})
        itype = interactive.get("type")
        reply_id = (
            interactive.get("button_reply", {}).get("id")
            if itype == "button_reply"
            else interactive.get("list_reply", {}).get("id")
        )

        if reply_id == "browse_cakes":
            products = db.query(Product).filter(Product.status == "available").all()
            await send_cake_list(sender_phone, products)
            return

        if reply_id == "track_order":
            user = db.query(User).filter(User.phone == sender_phone).first()
            if not user or not user.orders:
                await send_text(sender_phone, "You don't have any orders yet. Tap 'Order a Cake' to begin!")
                return
            latest = sorted(user.orders, key=lambda o: o.id, reverse=True)[0]
            await send_text(
                sender_phone,
                f"Order #{latest.id}\nStatus: {latest.order_status}\nTotal: Rs. {latest.total_amount}",
            )
            return

        if reply_id == "contact_bakery":
            await send_text(sender_phone, "You can reach BakeBridge at +91-9876543210 (9 AM - 9 PM).")
            return

        if reply_id and reply_id.startswith("cake_"):
            product_id = int(reply_id.split("_", 1)[1])
            product = db.query(Product).filter(Product.id == product_id).first()
            if not product:
                await send_text(sender_phone, "That cake is no longer available. Please pick another.")
                return
            user_sessions[sender_phone] = {"step": "awaiting_message", "product_id": product.id}
            await send_text(
                sender_phone,
                f"Great choice: *{product.name}* ({product.weight}, Rs. {product.price}).\n\n"
                "Reply with the message you want written on the cake (or type *skip*):",
            )
            return

    if msg_type == "text":
        text = message.get("text", {}).get("body", "").strip()

        if session.get("step") == "awaiting_message":
            product = db.query(Product).filter(Product.id == session["product_id"]).first()
            user_sessions.pop(sender_phone, None)
            if not product:
                await send_main_menu(sender_phone)
                return

            customer = _get_or_create_customer(db, sender_phone, sender_name)
            cake_msg = None if text.lower() == "skip" else text[:200]
            order = Order(
                customer_id=customer.id,
                cake_message=cake_msg,
                total_amount=Decimal(product.price),
                payment_method="cash",
                payment_status="pending",
                order_status="Pending",
                order_source="whatsapp",
            )
            db.add(order)
            db.flush()
            db.add(OrderItem(order_id=order.id, product_id=product.id, quantity=1, price=product.price))
            db.commit()
            db.refresh(order)

            await send_text(
                sender_phone,
                f"Order Confirmed! (#{order.id})\n"
                f"Cake: {product.name} ({product.weight})\n"
                f"Message: {cake_msg or 'None'}\n"
                f"Total: Rs. {order.total_amount}\n"
                f"Status: {order.order_status}",
            )
            return

        await send_main_menu(sender_phone)
