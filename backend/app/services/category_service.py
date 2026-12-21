import re
from sqlalchemy.orm import Session

from app.models.bakery import Category


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")


class CategoryService:
    def __init__(self, db: Session):
        self.db = db

    def list_categories(self, include_inactive: bool = False) -> list[Category]:
        q = self.db.query(Category)
        if not include_inactive:
            q = q.filter(Category.is_active.is_(True))
        return q.order_by(Category.name.asc()).all()

    def create_category(self, name: str, description: str | None = None) -> Category:
        cat = Category(name=name.strip(), slug=_slugify(name), description=description, is_active=True)
        self.db.add(cat)
        self.db.commit()
        self.db.refresh(cat)
        return cat

    def update_category(
        self, category_id: int, name: str | None = None, description: str | None = None, is_active: bool | None = None
    ) -> Category | None:
        cat = self.db.query(Category).filter(Category.id == category_id).first()
        if not cat:
            return None
        if name is not None:
            cat.name = name.strip()
            cat.slug = _slugify(name)
        if description is not None:
            cat.description = description
        if is_active is not None:
            cat.is_active = is_active
        self.db.commit()
        self.db.refresh(cat)
        return cat
