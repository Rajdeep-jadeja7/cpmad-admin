import logging
import uuid
import httpx

from app.core.config import get_settings

logger = logging.getLogger("bakebridge.supabase_storage")


class SupabaseStorageService:
    """Handles private Supabase Storage uploads and signed URL generation."""

    def __init__(self):
        settings = get_settings()
        self.base_url = settings.supabase_url.rstrip("/")
        self.service_key = settings.supabase_service_role_key
        self.bucket = settings.supabase_storage_bucket

    async def upload_custom_cake_image(self, data: bytes, mime_type: str, extension: str) -> str:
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
