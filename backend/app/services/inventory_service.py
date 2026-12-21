from sqlalchemy.orm import Session, joinedload

from app.models.bakery import InventoryTransaction, ProductVariant


class InventoryService:
    def __init__(self, db: Session):
        self.db = db

    def list_inventory(self) -> list[ProductVariant]:
        return self.db.query(ProductVariant).options(joinedload(ProductVariant.product)).order_by(ProductVariant.id.asc()).all()

    def get_by_product(self, product_id: int) -> list[ProductVariant]:
        return self.db.query(ProductVariant).filter(ProductVariant.product_id == product_id).all()

    def check_availability(self, variant: ProductVariant, quantity: int) -> tuple[bool, str]:
        if not variant.is_available:
            return False, f"Weight {variant.weight} is currently unavailable."
        if variant.is_made_to_order:
            return True, "Available (made to order)"
        if variant.stock_quantity is not None and variant.stock_quantity < quantity:
            return False, f"Insufficient stock for {variant.weight}. Available: {variant.stock_quantity}"
        return True, "In stock"

    def adjust_stock(self, variant_id: int, change_amount: int, reason: str, commit: bool = True) -> ProductVariant | None:
        variant = self.db.query(ProductVariant).filter(ProductVariant.id == variant_id).first()
        if not variant:
            return None
        if not variant.is_made_to_order:
            current = variant.stock_quantity or 0
            variant.stock_quantity = max(0, current + change_amount)
        self.db.add(InventoryTransaction(variant_id=variant.id, change_amount=change_amount, reason=reason))
        if commit:
            self.db.commit()
            self.db.refresh(variant)
        return variant
