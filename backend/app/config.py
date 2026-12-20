from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    # Database
    database_url: str = "sqlite:///./bakebridge.db"

    # WhatsApp Cloud API
    whatsapp_verify_token: str = "bakebridge_verify_token"
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_api_version: str = "v21.0"
    whatsapp_app_secret: str = ""
    whatsapp_business_account_id: str = ""

    # Supabase Storage
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "custom-cake-images"

    # URLs & Main Backend Integration
    frontend_base_url: str = "http://localhost:3000"
    backend_base_url: str = "http://localhost:8000"
    main_backend_base_url: str = "http://localhost:8001"
    internal_api_key: str = ""
    use_mock_main_backend: bool = True

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
