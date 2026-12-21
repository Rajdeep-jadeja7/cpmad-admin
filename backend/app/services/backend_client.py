import uuid
from sqlalchemy.orm import Session

from app.services.customer_service import normalize_phone
from app.services.order_service import OrderService
from app.services.product_service import ProductService


class MainBackendClient:
    """Direct in-process adapter connecting WhatsApp to shared BakeBridge services."""

    def __init__(self, db: Session):
        self.db = db
        self.products = ProductService(db)
        self.orders = OrderService(db)

    def _serialize_variant(self, v) -> dict:
        return {
            "id": v.id,
            "weight": v.weight,
            "price": float(v.price) if v.price is not None else None,
            "is_available": v.is_available,
            "stock_quantity": v.stock_quantity,
            "is_made_to_order": v.is_made_to_order,
        }

    def _serialize_product(self, p) -> dict:
        priced_variants = [v for v in p.variants if v.price is not None and v.is_available]
        first_variant = priced_variants[0] if priced_variants else (p.variants[0] if p.variants else None)
        return {
            "id": p.id,
            "product_code": p.product_code,
            "name": p.name or p.product_code,
            "variant_id": first_variant.id if first_variant else None,
            "weight": first_variant.weight if first_variant else None,
            "price": float(first_variant.price) if first_variant and first_variant.price is not None else 0.0,
            "available": p.is_active and bool(priced_variants),
            "variants": [self._serialize_variant(v) for v in p.variants],
        }

    async def get_products(self) -> list[dict]:
        return [self._serialize_product(p) for p in self.products.list_products(active_only=True)]

    async def get_product(self, product_id: int) -> dict | None:
        p = self.products.get_by_id(product_id)
        return self._serialize_product(p) if p else None

    async def get_product_by_code(self, code: str) -> dict | None:
        p = self.products.get_by_code(code)
        return self._serialize_product(p) if p else None

    async def create_order(self, order_payload: dict) -> dict:
        items = []
        for item in order_payload.get("items", []):
            variant_id = item.get("variant_id")
            weight = item.get("weight") or item.get("selected_weight")
            if variant_id is None and not weight:
                raise ValueError(f"Missing variant/weight for product {item.get('product_id')}.")
            entry = {
                "product_id": item["product_id"],
                "quantity": item["quantity"],
            }
            if variant_id is not None:
                entry["variant_id"] = variant_id
            if weight:
                entry["selected_weight"] = weight
            items.append(entry)

        order = self.orders.create_order(
            whatsapp_number=order_payload["whatsapp_number"],
            items=items,
            fulfilment_type=order_payload.get("fulfilment_type") or "pickup",
            delivery_address=order_payload.get("fulfilment_details") if order_payload.get("fulfilment_type") == "delivery" else None,
            requested_datetime=order_payload.get("fulfilment_details") if order_payload.get("fulfilment_type") != "delivery" else None,
            customer_name=order_payload.get("customer_name"),
            order_source="whatsapp",
            idempotency_key=order_payload.get("idempotency_key"),
        )
        return {"order_id": order.order_number, "status": order.order_status, "final_total": float(order.final_total)}

    async def get_order_status(self, order_id: str, whatsapp_number: str) -> dict | None:
        order = self.orders.get_by_order_number(order_id)
        if not order:
            return None
        from app.models.conversation import Customer
        cust = self.db.query(Customer).filter(Customer.id == order.customer_id).first()
        if not cust or cust.whatsapp_number != normalize_phone(whatsapp_number):
            return None
        return {"order_id": order.order_number, "status": order.order_status}

    async def cancel_order(self, order_id: str, whatsapp_number: str) -> dict:
        order = self.orders.get_by_order_number(order_id)
        if not order:
            return {"cancelled": False, "reason": "Order not found."}
        from app.models.conversation import Customer
        cust = self.db.query(Customer).filter(Customer.id == order.customer_id).first()
        if not cust or cust.whatsapp_number != normalize_phone(whatsapp_number):
            return {"cancelled": False, "reason": "Order not found."}
        try:
            updated = self.orders.cancel_order(order.id)
            return {"cancelled": True, "order_id": updated.order_number, "status": updated.order_status}
        except ValueError as exc:
            return {"cancelled": False, "reason": str(exc)}

    async def create_order_from_custom_cake(self, request_code: str, payload: dict) -> dict:
        return {"order_id": f"BB-C-{uuid.uuid4().hex[:6].upper()}", "status": "CONFIRMED", "request_code": request_code}
