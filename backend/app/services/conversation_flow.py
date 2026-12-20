import json
import uuid
from sqlalchemy.orm import Session

from app.config import settings
from app.models.conversation import Conversation
from app.models.custom_cake import CustomCakeImage, CustomCakeRequest, SupportTicket
from app.services.backend_client import MainBackendClient
from app.services.media_service import MediaService
from app.services.supabase_storage import SupabaseStorageService
from app.services.whatsapp_client import WhatsAppClient
from app.utils.validators import validate_image_bytes, validate_positive_quantity


class ConversationFlow:
    """Persistent, rule-based state machine for BakeBridge WhatsApp ordering."""

    def __init__(self, db: Session):
        self.db = db
        self.wa = WhatsAppClient(db)
        self.backend = MainBackendClient()
        self.media = MediaService()
        self.storage = SupabaseStorageService()

    def _get_or_create_conv(self, phone: str) -> Conversation:
        conv = self.db.query(Conversation).filter(Conversation.whatsapp_number == phone).first()
        if not conv:
            conv = Conversation(whatsapp_number=phone, state="WELCOME", context_json="{}")
            self.db.add(conv)
            self.db.commit()
            self.db.refresh(conv)
        return conv

    def _set_state(self, conv: Conversation, state: str, context: dict | None = None) -> None:
        conv.state = state
        if context is not None:
            conv.context_json = json.dumps(context)
        self.db.commit()

    async def _send_main_menu(self, phone: str, conv: Conversation) -> None:
        self._set_state(conv, "MAIN_MENU", {})
        await self.wa.send_list(
            to=phone,
            header="Welcome to BakeBridge!",
            body="We are happy to help you with your bakery orders.\n\nHow can we help you today?",
            button_label="Open Menu",
            sections=[
                {
                    "title": "BakeBridge Services",
                    "rows": [
                        {"id": "menu_browse", "title": "Browse Products", "description": "View our fresh cakes & pastries"},
                        {"id": "menu_order", "title": "Place an Order", "description": "Order from our catalogue"},
                        {"id": "menu_custom", "title": "Custom Cake", "description": "Design your own cake with a photo"},
                        {"id": "menu_track", "title": "Track My Order", "description": "Check live order status"},
                        {"id": "menu_cancel", "title": "Cancel My Order", "description": "Request order cancellation"},
                        {"id": "menu_support", "title": "Contact Support", "description": "Talk to our bakery team"},
                    ],
                }
            ],
        )

    async def handle_message(self, phone: str, sender_name: str, message: dict) -> None:
        conv = self._get_or_create_conv(phone)
        msg_type = message.get("type")
        text = message.get("text", {}).get("body", "").strip() if msg_type == "text" else ""

        if text.lower() in {"hi", "hello", "menu", "restart", "start"}:
            conv.human_handoff = False
            await self._send_main_menu(phone, conv)
            return

        if conv.human_handoff:
            return  # Admin is handling this conversation

        reply_id = None
        if msg_type == "interactive":
            inter = message.get("interactive", {})
            reply_id = (
                inter.get("button_reply", {}).get("id")
                if inter.get("type") == "button_reply"
                else inter.get("list_reply", {}).get("id")
            )

        # Handle Main Menu selections
        if reply_id in {"menu_browse", "menu_order"}:
            await self._show_products(phone, conv)
            return
        if reply_id == "menu_custom":
            self._set_state(conv, "CUSTOM_CAKE_IMAGE_PENDING", {"sender_name": sender_name})
            await self.wa.send_text(
                phone,
                "Great! Let's create your custom cake.\n\nPlease send us a reference image of the cake design you want.",
            )
            return
        if reply_id == "menu_track":
            self._set_state(conv, "ORDER_TRACKING", {})
            await self.wa.send_text(phone, "Please enter your Order ID (e.g., BB1001):")
            return
        if reply_id == "menu_cancel":
            self._set_state(conv, "ORDER_CANCELLATION", {})
            await self.wa.send_text(phone, "Please enter the Order ID you would like to cancel:")
            return
        if reply_id == "menu_support":
            self._set_state(conv, "HUMAN_SUPPORT", {})
            await self.wa.send_text(phone, "Please describe your issue and our bakery team will assist you shortly:")
            return

        # Route by current state
        context = json.loads(conv.context_json or "{}")

        if conv.state == "BROWSE_PRODUCTS" and reply_id and reply_id.startswith("prod_"):
            prod_id = int(reply_id.split("_", 1)[1])
            product = await self.backend.get_product(prod_id)
            if not product or not product.get("available", True):
                await self.wa.send_text(phone, "Sorry, that product is currently unavailable. Please choose another.")
                return
            context["selected_product"] = product
            self._set_state(conv, "SELECT_QUANTITY", context)
            await self.wa.send_text(phone, f"You selected *{product['name']}* (₹{product['price']}).\nHow many would you like?")
            return

        if conv.state == "SELECT_QUANTITY" and text:
            qty = validate_positive_quantity(text)
            if not qty:
                await self.wa.send_text(phone, "Please enter a valid quantity (1 to 50).")
                return
            prod = context["selected_product"]
            cart = context.get("cart", [])
            cart.append({"product_id": prod["id"], "name": prod["name"], "price": prod["price"], "quantity": qty})
            context["cart"] = cart
            self._set_state(conv, "SELECT_FULFILLMENT", context)
            await self.wa.send_buttons(
                phone,
                f"Added {qty} x {prod['name']} to your cart.\n\nWould you like to add more items or proceed?",
                [("add_more", "Add More"), ("checkout_pickup", "Pickup"), ("checkout_delivery", "Home Delivery")],
            )
            return

        if conv.state == "SELECT_FULFILLMENT":
            if reply_id == "add_more":
                await self._show_products(phone, conv)
                return
            if reply_id in {"checkout_pickup", "checkout_delivery"}:
                fulfilment = "pickup" if reply_id == "checkout_pickup" else "delivery"
                context["fulfilment_type"] = fulfilment
                self._set_state(conv, "COLLECT_CUSTOMER_DETAILS", context)
                prompt = (
                    "Please enter your preferred pickup date and time (e.g., Tomorrow 5 PM):"
                    if fulfilment == "pickup"
                    else "Please enter your full delivery address (Street, Area, City, Pincode):"
                )
                await self.wa.send_text(phone, prompt)
                return

        if conv.state == "COLLECT_CUSTOMER_DETAILS" and text:
            context["fulfilment_details"] = text
            cart = context.get("cart", [])
            total = sum(item["price"] * item["quantity"] for item in cart)
            lines = "\n".join(f"{item['name']} - {item['quantity']}" for item in cart)
            summary = (
                f"Your Order Summary\n\n{lines}\n\n"
                f"Total: ₹{total:.2f}\n"
                f"Fulfilment: {context['fulfilment_type'].title()} ({text})\n\n"
                "Would you like to confirm this order?"
            )
            self._set_state(conv, "AWAITING_CONFIRMATION", context)
            await self.wa.send_buttons(phone, summary, [("confirm_order", "Confirm Order"), ("cancel_flow", "Cancel")])
            return

        if conv.state == "AWAITING_CONFIRMATION":
            if reply_id == "confirm_order":
                order = await self.backend.create_order({
                    "whatsapp_number": phone,
                    "customer_name": sender_name,
                    "items": context.get("cart", []),
                    "fulfilment_type": context.get("fulfilment_type"),
                    "fulfilment_details": context.get("fulfilment_details"),
                })
                self._set_state(conv, "MAIN_MENU", {})
                await self.wa.send_text(
                    phone,
                    f"Order Confirmed! Order ID: *{order['order_id']}*\nStatus: {order['status']}\n\nType *menu* anytime to return to the main menu.",
                )
                return
            if reply_id == "cancel_flow":
                await self._send_main_menu(phone, conv)
                return

        if conv.state == "CUSTOM_CAKE_IMAGE_PENDING":
            if msg_type != "image":
                await self.wa.send_text(phone, "Please send a *photo/image* of the cake design you want.")
                return
            media_id = message.get("image", {}).get("id")
            try:
                raw_bytes = await self.media.download_whatsapp_media(media_id)
                valid, mime_or_err, ext = validate_image_bytes(raw_bytes)
                if not valid:
                    await self.wa.send_text(phone, mime_or_err)
                    return
                storage_path = await self.storage.upload_custom_cake_image(raw_bytes, mime_or_err, ext)
            except Exception:
                await self.wa.send_text(phone, "Sorry, we couldn't process that image. Please try sending it again.")
                return

            req_code = f"BB-CUSTOM-{uuid.uuid4().hex[:6].upper()}"
            req = CustomCakeRequest(
                request_code=req_code,
                whatsapp_number=phone,
                customer_name=sender_name,
                status="DETAILS_PENDING",
            )
            self.db.add(req)
            self.db.flush()
            self.db.add(
                CustomCakeImage(
                    request_id=req.id,
                    storage_path=storage_path,
                    mime_type=mime_or_err,
                    file_size_bytes=len(raw_bytes),
                )
            )
            self.db.commit()
            self._set_state(conv, "CUSTOM_CAKE_DETAILS", {"request_code": req_code})
            form_url = f"{settings.frontend_base_url.rstrip('/')}/custom-cake/{req_code}"
            await self.wa.send_text(
                phone,
                f"Thank you for sharing your cake design!\n\nPlease complete the following form so our bakery team can understand your requirements:\n{form_url}",
            )
            return

        if conv.state == "CUSTOM_CAKE_APPROVAL_PENDING" and reply_id in {"accept_quote", "reject_quote"}:
            req_code = context.get("request_code")
            req = self.db.query(CustomCakeRequest).filter(CustomCakeRequest.request_code == req_code).first()
            if not req:
                await self._send_main_menu(phone, conv)
                return
            if reply_id == "accept_quote":
                order = await self.backend.create_order_from_custom_cake(
                    req_code, {"whatsapp_number": phone, "quoted_price": float(req.quoted_price or 0)}
                )
                req.status = "ORDER_CREATED"
                req.main_backend_order_id = order["order_id"]
                self.db.commit()
                self._set_state(conv, "MAIN_MENU", {})
                await self.wa.send_text(phone, f"Quotation accepted! Your custom cake order *{order['order_id']}* is confirmed.")
            else:
                req.status = "REJECTED"
                self.db.commit()
                self._set_state(conv, "MAIN_MENU", {})
                await self.wa.send_text(phone, "Quotation declined. Type *menu* anytime if you'd like to start a new request.")
            return

        if conv.state == "ORDER_TRACKING" and text:
            order = await self.backend.get_order_status(text, phone)
            self._set_state(conv, "MAIN_MENU", {})
            if not order:
                await self.wa.send_text(phone, f"Order *{text}* was not found for your number.")
            else:
                await self.wa.send_text(phone, f"Your order *{order['order_id']}* is currently *{order['status']}*.")
            return

        if conv.state == "ORDER_CANCELLATION" and text:
            result = await self.backend.cancel_order(text, phone)
            self._set_state(conv, "MAIN_MENU", {})
            if result.get("cancelled"):
                await self.wa.send_text(phone, f"Order *{text}* has been cancelled.")
            else:
                await self.wa.send_text(phone, f"Could not cancel order: {result.get('reason', 'Unknown error')}")
            return

        if conv.state == "HUMAN_SUPPORT" and text:
            self.db.add(SupportTicket(whatsapp_number=phone, description=text))
            conv.human_handoff = True
            self.db.commit()
            await self.wa.send_text(
                phone,
                "Thank you! Your support request has been logged and our bakery team will reply here shortly.",
            )
            return

        await self._send_main_menu(phone, conv)

    async def _show_products(self, phone: str, conv: Conversation) -> None:
        products = await self.backend.get_products()
        if not products:
            await self.wa.send_text(phone, "Sorry, no products are available right now.")
            return
        self._set_state(conv, "BROWSE_PRODUCTS", json.loads(conv.context_json or "{}"))
        rows = [
            {
                "id": f"prod_{p['id']}",
                "title": p["name"][:24],
                "description": f"{p.get('weight', '')} - ₹{p['price']}",
            }
            for p in products[:10]
        ]
        await self.wa.send_list(
            to=phone,
            header="BakeBridge Menu",
            body="Select a product to add to your order:",
            button_label="View Products",
            sections=[{"title": "Available Items", "rows": rows}],
        )
