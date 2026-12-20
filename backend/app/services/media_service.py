import httpx

from app.config import settings


class MediaService:
    """Downloads media files from Meta's WhatsApp Cloud API."""

    async def download_whatsapp_media(self, media_id: str) -> bytes:
        """Fetch temporary media URL from Meta Graph API and download the raw bytes."""
        if not settings.whatsapp_access_token:
            raise RuntimeError("WHATSAPP_ACCESS_TOKEN is not configured.")

        headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}"}
        meta_url = f"https://graph.facebook.com/{settings.whatsapp_api_version}/{media_id}"

        async with httpx.AsyncClient(timeout=15.0) as client:
            info_resp = await client.get(meta_url, headers=headers)
            info_resp.raise_for_status()
            download_url = info_resp.json().get("url")
            if not download_url:
                raise ValueError("Meta media response did not include a download URL.")

            file_resp = await client.get(download_url, headers=headers)
            file_resp.raise_for_status()
            return file_resp.content
