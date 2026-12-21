from decimal import Decimal
from sqlalchemy.orm import Session, joinedload

from app.models.bakery import Product, ProductVariant


class ProductService:
    def __init__(self, db: Session):
        self.db = db

    def list_products(self, active_only: bool = True, featured_only: bool = False) -> list[Product]:
        q = self.db.query(Product).options(joinedload(Product.variants), joinedload(Product.category))
        if active_only:
            q = q.filter(Product.is_active.is_(True))
        if featured_only:
            q = q.filter(Product.is_featured.is_(True))
        return q.order_by(Product.id.asc()).all()

    def get_by_id(self, product_id: int) -> Product | None:
        return (
            self.db.query(Product)
            .options(joinedload(Product.variants), joinedload(Product.category))
            .filter(Product.id == product_id)
            .first()
        )

    def get_by_code(self, product_code: str) -> Product | None:
        code = product_code.strip().upper()
        return (
            self.db.query(Product)
            .options(joinedload(Product.variants), joinedload(Product.category))
            .filter(Product.product_code == code)
            .first()
        )

    def create_product(
        self,
        product_code: str,
        name: str | None = None,
        description: str | None = None,
        category_id: int | None = None,
        image_url: str | None = None,
        catalogue_page: int | None = None,
        is_active: bool = False,
        is_featured: bool = False,
        needs_review: bool = True,
        review_notes: str | None = None,
        variants: list[dict] | None = None,
    ) -> Product:
        product = Product(
            product_code=product_code.strip().upper(),
            name=name,
            description=description,
            category_id=category_id,
            image_url=image_url,
            catalogue_page=catalogue_page,
            is_active=is_active,
            is_featured=is_featured,
            needs_review=needs_review,
            review_notes=review_notes,
        )
        self.db.add(product)
        self.db.flush()

        for v in variants or []:
            self.db.add(
                ProductVariant(
                    product_id=product.id,
                    weight=v["weight"].strip().upper(),
                    price=Decimal(str(v["price"])) if v.get("price") is not None else None,
                    is_available=v.get("is_available", True),
                    stock_quantity=v.get("stock_quantity"),
                    is_made_to_order=v.get("is_made_to_order", True),
                    daily_capacity=v.get("daily_capacity"),
                )
            )
        self.db.commit()
        self.db.refresh(product)
        return product

    def update_product(self, product_id: int, **fields) -> Product | None:
        product = self.get_by_id(product_id)
        if not product:
            return None
        for key in ("name", "description", "category_id", "image_url", "is_active", "is_featured", "needs_review", "review_notes"):
            if key in fields and fields[key] is not None:
                setattr(product, key, fields[key])
        self.db.commit()
        self.db.refresh(product)
        return product

    def deactivate_product(self, product_id: int) -> Product | None:
        return self.update_product(product_id, is_active=False)
