import re
from sqlalchemy.orm import Session

from app.models.conversation import Customer


def normalize_phone(phone: str) -> str:
    digits = re.sub(r"\D+", "", phone or "")
    if len(digits) == 10:
        return f"91{digits}"
    return digits


class CustomerService:
    def __init__(self, db: Session):
        self.db = db

    def list_customers(self) -> list[Customer]:
        return self.db.query(Customer).order_by(Customer.id.desc()).all()

    def get_by_id(self, customer_id: int) -> Customer | None:
        return self.db.query(Customer).filter(Customer.id == customer_id).first()

    def get_or_create_by_phone(
        self,
        whatsapp_number: str,
        name: str | None = None,
        address: str | None = None,
        email: str | None = None,
    ) -> Customer:
        norm = normalize_phone(whatsapp_number)
        customer = self.db.query(Customer).filter(Customer.whatsapp_number == norm).first()
        if not customer:
            customer = Customer(whatsapp_number=norm, name=name, address=address, email=email)
            self.db.add(customer)
            self.db.commit()
            self.db.refresh(customer)
            return customer

        updated = False
        if name and not customer.name:
            customer.name = name
            updated = True
        if address and not customer.address:
            customer.address = address
            updated = True
        if email and not customer.email:
            customer.email = email
            updated = True
        if updated:
            self.db.commit()
            self.db.refresh(customer)
        return customer
