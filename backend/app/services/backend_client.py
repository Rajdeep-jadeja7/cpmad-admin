import logging
import uuid
import httpx

from app.config import settings

logger = logging.getLogger("bakebridge.backend_client")

# Clearly separated local mock data for development when main backend is offline
_MOCK_PRODUCTS = [
    {"id": 1, "name": "Belgian Chocolate Truffle", "category": "Chocolate Cakes", "weight": "500g", "price": 550.0, "available": True},
    {"id": 2, "name": "Classic Pineapple", "category": "Birthday Cakes", "weight": "500g", "price": 450.0, "available": True},
    {"id": 3, "name": "Red Velvet Cream Cheese", "category": "Birthday Cakes", "weight": "1kg", "price": 950.0, "available": True},
    {"id": 4, "name": "Vanilla Bean Pastry", "category": "Pastries", "weight": "1 pc", "price": 75.0, "available": True},
]
_MOCK_ORDERS: dict[str, dict] = {}


class MainBackendClient:
    """Adapter for communicating with the authoritative Main BakeBridge Backend."""

    def __init__(self):
        self.base_url = settings.main_backend_base_url.rstrip("/")
        self.headers = {"X-Internal-API-Key": settings.internal_api_key} if settings.internal_api_key else {}

    async def get_products(self) -> list[dict]:
        if settings.use_mock_main_backend:
            return [p for p in _MOCK_PRODUCTS if p["available"]]

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{self.base_url}/api/products", headers=self.headers)
            resp.raise_for_status()
            return resp.json()

    async def get_product(self, product_id: int) -> dict | None:
        if settings.use_mock_main_backend:
            return next((p for p in _MOCK_PRODUCTS if p["id"] == product_id), None)

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{self.base_url}/api/products/{product_id}", headers=self.headers)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.json()

    async def create_order(self, order_payload: dict) -> dict:
        if settings.use_mock_main_backend:
            order_id = f"BB{1000 + len(_MOCK_ORDERS) + 1}"
            order = {
                "order_id": order_id,
                "status": "PENDING",
                "payment_status": "PAYMENT_PENDING",
                **order_payload,
            }
            _MOCK_ORDERS[order_id] = order
            return order

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(f"{self.base_url}/api/orders", json=order_payload, headers=self.headers)
            resp.raise_for_status()
            return resp.json()

    async def get_order_status(self, order_id: str, whatsapp_number: str) -> dict | None:
        if settings.use_mock_main_backend:
            order = _MOCK_ORDERS.get(order_id.upper())
            if not order or order.get("whatsapp_number") != whatsapp_number:
                return None
            return order

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{self.base_url}/api/orders/{order_id}/status",
                params={"whatsapp_number": whatsapp_number},
                headers=self.headers,
            )
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.json()

    async def cancel_order(self, order_id: str, whatsapp_number: str) -> dict:
        if settings.use_mock_main_backend:
            order = _MOCK_ORDERS.get(order_id.upper())
            if not order or order.get("whatsapp_number") != whatsapp_number:
                return {"cancelled": False, "reason": "Order not found."}
            if order["status"] in {"DISPATCHED", "COMPLETED", "CANCELLED"}:
                return {"cancelled": False, "reason": f"Order cannot be cancelled in {order['status']} state."}
            order["status"] = "CANCELLED"
            return {"cancelled": True, "order_id": order_id.upper(), "status": "CANCELLED"}

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{self.base_url}/api/orders/{order_id}/cancel",
                json={"whatsapp_number": whatsapp_number},
                headers=self.headers,
            )
            resp.raise_for_status()
            return resp.json()

    async def create_order_from_custom_cake(self, request_code: str, payload: dict) -> dict:
        if settings.use_mock_main_backend:
            order_id = f"BB-C-{uuid.uuid4().hex[:6].upper()}"
            order = {"order_id": order_id, "status": "CONFIRMED", "request_code": request_code, **payload}
            _MOCK_ORDERS[order_id] = order
            return order

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{self.base_url}/api/custom-cake-requests/{request_code}/approval",
                json=payload,
                headers=self.headers,
            )
            resp.raise_for_status()
            return resp.json()
