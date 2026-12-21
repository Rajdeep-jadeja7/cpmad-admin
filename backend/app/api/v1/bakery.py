from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.services.catalogue_importer import import_catalogue
from app.services.category_service import CategoryService
from app.services.customer_service import CustomerService
from app.services.inventory_service import InventoryService
from app.services.order_service import OrderService
from app.services.product_service import ProductService

router = APIRouter(tags=["Bakery"])


class CategoryCreate(BaseModel):
    name: str
    description: str | None = None


class CategoryUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    is_active: bool | None = None


class VariantIn(BaseModel):
    weight: str
    price: float | None = None
    is_available: bool = True
    stock_quantity: int | None = None
    is_made_to_order: bool = True


class ProductCreate(BaseModel):
    product_code: str
    name: str | None = None
    description: str | None = None
    category_id: int | None = None
    image_url: str | None = None
    is_active: bool = False
    is_featured: bool = False
    variants: list[VariantIn] = []


class ProductUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    category_id: int | None = None
    image_url: str | None = None
    is_active: bool | None = None
    is_featured: bool | None = None
    needs_review: bool | None = None
    review_notes: str | None = None


class CustomerCreate(BaseModel):
    whatsapp_number: str
    name: str | None = None
    address: str | None = None
    email: str | None = None


class OrderItemIn(BaseModel):
    product_id: int
    selected_weight: str
    quantity: int


class OrderCreate(BaseModel):
    whatsapp_number: str
    customer_name: str | None = None
    fulfilment_type: str = "pickup"
    delivery_address: str | None = None
    requested_datetime: str | None = None
    items: list[OrderItemIn]


class OrderStatusUpdate(BaseModel):
    status: str


class InventoryAdjust(BaseModel):
    variant_id: int
    change_amount: int
    reason: str = "Admin adjustment"


@router.get("/categories")
def list_categories(include_inactive: bool = False, db: Session = Depends(get_db)):
    cats = CategoryService(db).list_categories(include_inactive=include_inactive)
    return [{"id": c.id, "name": c.name, "slug": c.slug, "is_active": c.is_active} for c in cats]


@router.post("/categories")
def create_category(
    payload: CategoryCreate,
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(get_current_admin),
):
    c = CategoryService(db).create_category(payload.name, payload.description)
    return {"id": c.id, "name": c.name, "slug": c.slug, "is_active": c.is_active}


@router.put("/categories/{category_id}")
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(get_current_admin),
):
    c = CategoryService(db).update_category(category_id, payload.name, payload.description, payload.is_active)
    if not c:
        raise HTTPException(status_code=404, detail="Category not found")
    return {"id": c.id, "name": c.name, "slug": c.slug, "is_active": c.is_active}


@router.get("/products")
def list_products(active_only: bool = True, featured_only: bool = False, db: Session = Depends(get_db)):
    products = ProductService(db).list_products(active_only=active_only, featured_only=featured_only)
    return [
        {
            "id": p.id,
            "product_code": p.product_code,
            "name": p.name,
            "is_active": p.is_active,
            "is_featured": p.is_featured,
            "needs_review": p.needs_review,
            "variants": [
                {"id": v.id, "weight": v.weight, "price": float(v.price) if v.price is not None else None, "is_available": v.is_available}
                for v in p.variants
            ],
        }
        for p in products
    ]


@router.get("/products/{product_id}")
def get_product(product_id: int, db: Session = Depends(get_db)):
    p = ProductService(db).get_by_id(product_id)
    if not p:
        raise HTTPException(status_code=404, detail="Product not found")
    return {
        "id": p.id,
        "product_code": p.product_code,
        "name": p.name,
        "is_active": p.is_active,
        "is_featured": p.is_featured,
        "needs_review": p.needs_review,
        "variants": [
            {"id": v.id, "weight": v.weight, "price": float(v.price) if v.price is not None else None, "is_available": v.is_available}
            for v in p.variants
        ],
    }


@router.post("/products")
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(get_current_admin),
):
    p = ProductService(db).create_product(
        product_code=payload.product_code,
        name=payload.name,
        description=payload.description,
        category_id=payload.category_id,
        image_url=payload.image_url,
        is_active=payload.is_active,
        is_featured=payload.is_featured,
        needs_review=False,
        variants=[v.model_dump() for v in payload.variants],
    )
    return {"id": p.id, "product_code": p.product_code}


@router.put("/products/{product_id}")
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(get_current_admin),
):
    p = ProductService(db).update_product(product_id, **payload.model_dump(exclude_unset=True))
    if not p:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"id": p.id, "product_code": p.product_code, "is_active": p.is_active}


@router.delete("/products/{product_id}")
def deactivate_product(
    product_id: int,
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(get_current_admin),
):
    p = ProductService(db).deactivate_product(product_id)
    if not p:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"id": p.id, "is_active": p.is_active}


@router.post("/products/import-catalogue")
def run_catalogue_import(
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(get_current_admin),
):
    return import_catalogue(db)


@router.get("/customers")
def list_customers(db: Session = Depends(get_db), _admin: AdminUser = Depends(get_current_admin)):
    return [{"id": c.id, "whatsapp_number": c.whatsapp_number, "name": c.name} for c in CustomerService(db).list_customers()]


@router.get("/customers/{customer_id}")
def get_customer(customer_id: int, db: Session = Depends(get_db), _admin: AdminUser = Depends(get_current_admin)):
    c = CustomerService(db).get_by_id(customer_id)
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found")
    return {"id": c.id, "whatsapp_number": c.whatsapp_number, "name": c.name, "address": c.address, "email": c.email}


@router.post("/customers")
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db), _admin: AdminUser = Depends(get_current_admin)):
    c = CustomerService(db).get_or_create_by_phone(payload.whatsapp_number, payload.name, payload.address, payload.email)
    return {"id": c.id, "whatsapp_number": c.whatsapp_number}


@router.get("/orders")
def list_orders(db: Session = Depends(get_db), _admin: AdminUser = Depends(get_current_admin)):
    return [
        {"id": o.id, "order_number": o.order_number, "order_status": o.order_status, "final_total": float(o.final_total)}
        for o in OrderService(db).list_orders()
    ]


@router.get("/orders/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db), _admin: AdminUser = Depends(get_current_admin)):
    o = OrderService(db).get_by_id(order_id)
    if not o:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"id": o.id, "order_number": o.order_number, "order_status": o.order_status, "final_total": float(o.final_total)}


@router.post("/orders")
def create_order(payload: OrderCreate, db: Session = Depends(get_db), _admin: AdminUser = Depends(get_current_admin)):
    try:
        o = OrderService(db).create_order(
            whatsapp_number=payload.whatsapp_number,
            items=[i.model_dump() for i in payload.items],
            fulfilment_type=payload.fulfilment_type,
            delivery_address=payload.delivery_address,
            requested_datetime=payload.requested_datetime,
            customer_name=payload.customer_name,
            order_source="admin",
        )
        return {"id": o.id, "order_number": o.order_number, "final_total": float(o.final_total)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/orders/{order_id}/status")
def update_order_status(order_id: int, payload: OrderStatusUpdate, db: Session = Depends(get_db), _admin: AdminUser = Depends(get_current_admin)):
    try:
        o = OrderService(db).update_status(order_id, payload.status)
        return {"id": o.id, "order_number": o.order_number, "order_status": o.order_status}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: int, db: Session = Depends(get_db), _admin: AdminUser = Depends(get_current_admin)):
    try:
        o = OrderService(db).cancel_order(order_id)
        return {"id": o.id, "order_number": o.order_number, "order_status": o.order_status}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/inventory")
def list_inventory(db: Session = Depends(get_db), _admin: AdminUser = Depends(get_current_admin)):
    return [
        {"variant_id": v.id, "product_id": v.product_id, "weight": v.weight, "is_available": v.is_available, "stock_quantity": v.stock_quantity}
        for v in InventoryService(db).list_inventory()
    ]


@router.get("/inventory/{product_id}")
def get_inventory(product_id: int, db: Session = Depends(get_db), _admin: AdminUser = Depends(get_current_admin)):
    return [
        {"variant_id": v.id, "weight": v.weight, "is_available": v.is_available, "stock_quantity": v.stock_quantity}
        for v in InventoryService(db).get_by_product(product_id)
    ]


@router.patch("/inventory/{product_id}")
def adjust_inventory(product_id: int, payload: InventoryAdjust, db: Session = Depends(get_db), _admin: AdminUser = Depends(get_current_admin)):
    v = InventoryService(db).adjust_stock(payload.variant_id, payload.change_amount, payload.reason)
    if not v or v.product_id != product_id:
        raise HTTPException(status_code=404, detail="Variant not found for product")
    return {"variant_id": v.id, "stock_quantity": v.stock_quantity}
