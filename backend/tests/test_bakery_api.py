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
    assert report1["created_products"] > 140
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

    # Stock deducted
    variants = InventoryService(db).get_by_product(prod.id)
    assert variants[0].stock_quantity == 3

    # Valid transition
    order = order_svc.update_status(order.id, "CONFIRMED")
    assert order.order_status == "CONFIRMED"

    # Cancel
    order = order_svc.cancel_order(order.id)
    assert order.order_status == "CANCELLED"
