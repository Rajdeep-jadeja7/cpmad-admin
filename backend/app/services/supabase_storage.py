import logging
import uuid
import httpx

from app.config import settings

logger = logging.getLogger("bakebridge.supabase_storage")


class SupabaseStorageService:
    """Handles private Supabase Storage uploads and signed URL generation."""

    def __init__(self):
        self.base_url = settings.supabase_url.rstrip("/")
        self.service_key = settings.supabase_service_role_key
        self.bucket = settings.supabase_storage_bucket

    async def upload_custom_cake_image(self, data: bytes, mime_type: str, extension: str) -> str:
        """Upload validated image bytes to a private Supabase Storage bucket.

        Uses a random UUID filename (never customer phone numbers).
        Returns the storage object path.
        """
        object_path = f"requests/{uuid.uuid4().hex}.{extension}"

        if not self.base_url or not self.service_key:
            logger.info("Supabase credentials not configured. Simulated upload path: %s", object_path)
            return object_path

        url = f"{self.base_url}/storage/v1/object/{self.bucket}/{object_path}"
        headers = {
            "Authorization": f"Bearer {self.service_key}",
            "apikey": self.service_key,
            "Content-Type": mime_type,
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, content=data, headers=headers)
            resp.raise_for_status()
        return object_path

    async def create_signed_url(self, object_path: str, expires_in: int = 3600) -> str | None:
        """Generate a time-limited signed URL for admin viewing."""
        if not self.base_url or not self.service_key:
            return None

        url = f"{self.base_url}/storage/v1/object/sign/{self.bucket}/{object_path}"
        headers = {
            "Authorization": f"Bearer {self.service_key}",
            "apikey": self.service_key,
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, json={"expiresIn": expires_in}, headers=headers)
            resp.raise_for_status()
            signed = resp.json().get("signedURL")
            return f"{self.base_url}/storage/v1{signed}" if signed else None
