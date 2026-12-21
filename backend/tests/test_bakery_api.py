import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.session import Base
from app.services.catalogue_importer import import_catalogue
from app.services.category_service import CategoryService
from app.services.customer_service import CustomerService
from app.services.inventory_service import InventoryService
from app.services.order_service import OrderService
from app.services.product_service import ProductService


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def test_category_and_product_variants(db):
    cat = CategoryService(db).create_category("Birthday Cakes")
    assert cat.slug == "birthday-cakes"

    prod = ProductService(db).create_product(
        product_code="GK-01",
        name="Black Forest",
        category_id=cat.id,
        is_active=True,
        needs_review=False,
        variants=[
            {"weight": "500 GM", "price": 340.0},
            {"weight": "1 KG", "price": 650.0},
        ],
    )
    assert prod.product_code == "GK-01"
    assert len(prod.variants) == 2


def test_catalogue_import_idempotent_and_flags_duplicates(db):
    report1 = import_catalogue(db)
    assert report1["created_products"] == 150
    assert "GK-89" in report1["duplicates_flagged"]
    assert "GK-124" in report1["duplicates_flagged"]
    assert "GK-88" in report1["missing_codes"]

    report2 = import_catalogue(db)
    assert report2["created_products"] == 0
    assert report2["skipped_existing"] == report1["created_products"]


def test_order_server_side_pricing_and_status_transitions(db):
    prod = ProductService(db).create_product(
        product_code="GK-02",
        name="Chocolate Truffle",
        is_active=True,
        needs_review=False,
        variants=[{"weight": "500 GM", "price": 360.0, "is_made_to_order": False, "stock_quantity": 5}],
    )
    order_svc = OrderService(db)
    order = order_svc.create_order(
        whatsapp_number="9876543210",
        items=[{"product_id": prod.id, "selected_weight": "500 GM", "quantity": 2}],
    )
    assert float(order.final_total) == 720.0
    assert order.order_status == "PENDING"

    variants = InventoryService(db).get_by_product(prod.id)
    assert variants[0].stock_quantity == 3

    order = order_svc.update_status(order.id, "CONFIRMED")
    assert order.order_status == "CONFIRMED"

    order = order_svc.cancel_order(order.id)
    assert order.order_status == "CANCELLED"


def test_order_rollback_on_insufficient_stock_and_variant_spoof(db):
    ps = ProductService(db)
    p1 = ps.create_product(
        product_code="GK-R1",
        name="Item One",
        is_active=True,
        needs_review=False,
        variants=[{"weight": "1 KG", "price": 800.0, "is_made_to_order": False, "stock_quantity": 5}],
    )
    p2 = ps.create_product(
        product_code="GK-R2",
        name="Item Two",
        is_active=True,
        needs_review=False,
        variants=[{"weight": "1 KG", "price": 900.0, "is_made_to_order": False, "stock_quantity": 1}],
    )
    order_svc = OrderService(db)

    # Item 2 fails stock check -> Item 1 stock MUST roll back to 5
    with pytest.raises(ValueError, match="Insufficient stock"):
        order_svc.create_order(
            whatsapp_number="9876543210",
            items=[
                {"product_id": p1.id, "variant_id": p1.variants[0].id, "quantity": 2},
                {"product_id": p2.id, "variant_id": p2.variants[0].id, "quantity": 3},
            ],
        )
    assert InventoryService(db).get_by_product(p1.id)[0].stock_quantity == 5
    assert InventoryService(db).get_by_product(p2.id)[0].stock_quantity == 1

    # Passing p2's variant_id with p1's product_id MUST fail
    with pytest.raises(ValueError, match="not found"):
        order_svc.create_order(
            whatsapp_number="9876543210",
            items=[{"product_id": p1.id, "variant_id": p2.variants[0].id, "quantity": 1}],
        )


def test_order_idempotency_prevents_double_deduction(db):
    prod = ProductService(db).create_product(
        product_code="GK-IDEM",
        name="Idempotent Cake",
        is_active=True,
        needs_review=False,
        variants=[{"weight": "1 KG", "price": 750.0, "is_made_to_order": False, "stock_quantity": 5}],
    )
    order_svc = OrderService(db)
    o1 = order_svc.create_order(
        whatsapp_number="9876543210",
        items=[{"product_id": prod.id, "variant_id": prod.variants[0].id, "quantity": 2}],
        idempotency_key="wa:919876543210:wamid.999",
    )
    o2 = order_svc.create_order(
        whatsapp_number="9876543210",
        items=[{"product_id": prod.id, "variant_id": prod.variants[0].id, "quantity": 2}],
        idempotency_key="wa:919876543210:wamid.999",
    )
    assert o1.id == o2.id
    assert InventoryService(db).get_by_product(prod.id)[0].stock_quantity == 3
