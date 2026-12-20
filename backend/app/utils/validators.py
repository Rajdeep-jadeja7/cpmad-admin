from io import BytesIO
from PIL import Image, UnidentifiedImageError

ALLOWED_IMAGE_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


def validate_positive_quantity(text: str, max_qty: int = 50) -> int | None:
    """Parse and validate a positive integer quantity."""
    try:
        qty = int(text.strip())
        if 1 <= qty <= max_qty:
            return qty
    except (ValueError, AttributeError):
        pass
    return None


def validate_image_bytes(data: bytes) -> tuple[bool, str, str]:
    """Verify actual image content with Pillow and enforce size/type limits.

    Returns: (is_valid, mime_type_or_error, extension)
    """
    if not data:
        return False, "Empty image file.", ""
    if len(data) > MAX_IMAGE_SIZE_BYTES:
        return False, "Image exceeds maximum allowed size of 5 MB.", ""

    try:
        with Image.open(BytesIO(data)) as img:
            img.verify()
            fmt = (img.format or "").upper()
    except (UnidentifiedImageError, Exception):
        return False, "Invalid or corrupted image file.", ""

    if fmt not in ALLOWED_IMAGE_FORMATS:
        return False, "Unsupported image format. Please send a JPEG, PNG, or WEBP image.", ""

    ext = "jpg" if fmt == "JPEG" else fmt.lower()
    return True, ALLOWED_IMAGE_FORMATS[fmt], ext
