from sqlalchemy.orm import Session

from app.models.bakery import Product, ProductVariant

# Extracted from the 13-page scanned BakeBridge cake catalogue PDF.
# Handwritten prices are intentionally omitted (price=None, is_active=False, needs_review=True).
CATALOGUE_ENTRIES: list[tuple[str, str, int]] = [
    # Page 2: GK-01 to GK-15
    ("GK-01", "500 GM", 2), ("GK-02", "500 GM", 2), ("GK-03", "500 GM", 2),
    ("GK-04", "500 GM", 2), ("GK-05", "500 GM", 2), ("GK-06", "500 GM", 2),
    ("GK-07", "500 GM", 2), ("GK-08", "500 GM", 2), ("GK-09", "500 GM", 2),
    ("GK-10", "500 GM", 2), ("GK-11", "500 GM", 2), ("GK-12", "500 GM", 2),
    ("GK-13", "500 GM", 2), ("GK-14", "500 GM", 2), ("GK-15", "500 GM", 2),
    # Page 3: GK-31 to GK-45
    ("GK-31", "1 KG", 3), ("GK-32", "1 KG", 3), ("GK-33", "1 KG", 3),
    ("GK-34", "1 KG", 3), ("GK-35", "1 KG", 3), ("GK-36", "1 KG", 3),
    ("GK-37", "1 KG", 3), ("GK-38", "1 KG", 3), ("GK-39", "2 KG", 3),
    ("GK-40", "1 KG", 3), ("GK-41", "1 KG", 3), ("GK-42", "1 KG", 3),
    ("GK-43", "1 KG", 3), ("GK-44", "1 KG", 3), ("GK-45", "1 KG", 3),
    # Page 4: GK-16 to GK-30
    ("GK-16", "1 KG", 4), ("GK-17", "1 KG", 4), ("GK-18", "1 KG", 4),
    ("GK-19", "1 KG", 4), ("GK-20", "1 KG", 4), ("GK-21", "1.5 KG", 4),
    ("GK-22", "1 KG", 4), ("GK-23", "1.5 KG", 4), ("GK-24", "1 KG", 4),
    ("GK-25", "1 KG", 4), ("GK-26", "1 KG", 4), ("GK-27", "1 KG", 4),
    ("GK-28", "1 KG", 4), ("GK-29", "1 KG", 4), ("GK-30", "1.5 KG", 4),
    # Page 5: GK-61 to GK-75
    ("GK-61", "1.5 KG", 5), ("GK-62", "1 KG", 5), ("GK-63", "1 KG", 5),
    ("GK-64", "1.5 KG", 5), ("GK-65", "1 KG", 5), ("GK-66", "1 KG", 5),
    ("GK-67", "1 KG", 5), ("GK-68", "1 KG", 5), ("GK-69", "1 KG", 5),
    ("GK-70", "1 KG", 5), ("GK-71", "1.5 KG", 5), ("GK-72", "1 KG", 5),
    ("GK-73", "1 KG", 5), ("GK-74", "1 KG", 5), ("GK-75", "1 KG", 5),
    # Page 6: GK-76 to GK-90 (GK-88 absent; GK-89 appears twice)
    ("GK-76", "1.5 KG", 6), ("GK-77", "1.5 KG", 6), ("GK-78", "1 KG", 6),
    ("GK-79", "1 KG", 6), ("GK-80", "1 KG", 6), ("GK-81", "1 KG", 6),
    ("GK-82", "1 KG", 6), ("GK-83", "1.5 KG", 6), ("GK-84", "1 KG", 6),
    ("GK-85", "1 KG", 6), ("GK-86", "1 KG", 6), ("GK-87", "1 KG", 6),
    ("GK-89", "2 KG", 6), ("GK-89", "3 KG", 6), ("GK-90", "2 KG", 6),
    # Page 7: GK-46 to GK-60
    ("GK-46", "1 KG", 7), ("GK-47", "1.5 KG", 7), ("GK-48", "1 KG", 7),
    ("GK-49", "2 KG", 7), ("GK-50", "1 KG", 7), ("GK-51", "1.5 KG", 7),
    ("GK-52", "1 KG", 7), ("GK-53", "1 KG", 7), ("GK-54", "1 KG", 7),
    ("GK-55", "2 KG", 7), ("GK-56", "1 KG", 7), ("GK-57", "1 KG", 7),
    ("GK-58", "1 KG", 7), ("GK-59", "1 KG", 7), ("GK-60", "1 KG", 7),
    # Page 8: GK-103 to GK-113
    ("GK-103", "1.5 KG", 8), ("GK-104", "2 KG", 8), ("GK-105", "1.5 KG", 8),
    ("GK-106", "1 KG", 8), ("GK-107", "1.5 KG", 8), ("GK-108", "1 KG", 8),
    ("GK-109", "2 KG", 8), ("GK-110", "1 KG", 8), ("GK-111", "1 KG", 8),
    ("GK-112", "3 KG", 8), ("GK-113", "3 KG", 8),
    # Page 9: GK-114 to GK-124 (GK-124 appears twice)
    ("GK-114", "1 KG", 9), ("GK-115", "1 KG", 9), ("GK-116", "1.5 KG", 9),
    ("GK-117", "1 KG", 9), ("GK-118", "1 KG", 9), ("GK-119", "2 KG", 9),
    ("GK-120", "3 KG", 9), ("GK-121", "3 KG", 9), ("GK-122", "3 KG", 9),
    ("GK-123", "3 KG", 9), ("GK-124", "3 KG", 9), ("GK-124", "5 KG", 9),
    # Page 10: GK-91 to GK-102
    ("GK-91", "1.5 KG", 10), ("GK-92", "2 KG", 10), ("GK-93", "2 KG", 10),
    ("GK-94", "1 KG", 10), ("GK-95", "2 KG", 10), ("GK-96", "1 KG", 10),
    ("GK-97", "2 KG", 10), ("GK-98", "1 KG", 10), ("GK-99", "1 KG", 10),
    ("GK-100", "1.5 KG", 10), ("GK-101", "1 KG", 10), ("GK-102", "1 KG", 10),
    # Page 11: GK-134 to GK-145
    ("GK-134", "1 KG", 11), ("GK-135", "1 KG", 11), ("GK-136", "1.5 KG", 11),
    ("GK-137", "1 KG", 11), ("GK-138", "1 KG", 11), ("GK-139", "1 KG", 11),
    ("GK-140", "1 KG", 11), ("GK-141", "1 KG", 11), ("GK-142", "1 KG", 11),
    ("GK-143", "1 KG", 11), ("GK-144", "2 KG", 11), ("GK-145", "2 KG", 11),
    # Page 12: GK-125 to GK-133
    ("GK-125", "5 KG", 12), ("GK-126", "5 KG", 12), ("GK-127", "5 KG", 12),
    ("GK-128", "5 KG", 12), ("GK-129", "5 KG", 12), ("GK-130", "5 KG", 12),
    ("GK-131", "5 KG", 12), ("GK-132", "5 KG", 12), ("GK-133", "5 KG", 12),
    # Page 13: GK-146 to GK-151
    ("GK-146", "2 KG", 13), ("GK-147", "2 KG", 13), ("GK-148", "2 KG", 13),
    ("GK-149", "2 KG", 13), ("GK-150", "2 KG", 13), ("GK-151", "2 KG", 13),
]


def import_catalogue(db: Session) -> dict:
    """Idempotently import scanned catalogue entries, flagging duplicates and unverified prices."""
    created_products = 0
    skipped_existing = 0
    duplicates_flagged: list[str] = []

    seen_codes: dict[str, list[tuple[str, int]]] = {}
    for code, weight, page in CATALOGUE_ENTRIES:
        seen_codes.setdefault(code, []).append((weight, page))

    for code, variants_info in seen_codes.items():
        is_duplicate = len(variants_info) > 1
        if is_duplicate:
            duplicates_flagged.append(code)

        existing = db.query(Product).filter(Product.product_code == code).first()
        if existing:
            skipped_existing += 1
            continue

        notes = (
            f"Duplicate code in catalogue on page {variants_info[0][1]} with weights {[v[0] for v in variants_info]}. Manual review required."
            if is_duplicate
            else "Imported from scanned catalogue; name, category, image, and confirmed price require admin review."
        )
        product = Product(
            product_code=code,
            name=None,
            catalogue_page=variants_info[0][1],
            is_active=False,
            is_featured=False,
            needs_review=True,
            review_notes=notes,
        )
        db.add(product)
        db.flush()

        for weight, _page in variants_info:
            db.add(
                ProductVariant(
                    product_id=product.id,
                    weight=weight,
                    price=None,
                    is_available=True,
                    is_made_to_order=True,
                )
            )
        created_products += 1

    db.commit()
    return {
        "total_entries_scanned": len(CATALOGUE_ENTRIES),
        "created_products": created_products,
        "skipped_existing": skipped_existing,
        "duplicates_flagged": duplicates_flagged,
        "missing_codes": ["GK-88"],
    }
