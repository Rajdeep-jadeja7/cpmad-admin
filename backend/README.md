# BakeBridge – WhatsApp Automation Module

Modular FastAPI service for **BakeBridge** that handles customer ordering, custom cake image uploads (via private Supabase Storage), order tracking, cancellation, and automated WhatsApp notifications using Meta's official **WhatsApp Business Cloud API**.

## Architecture

```
Customer WhatsApp
  → Meta WhatsApp Cloud API
  → FastAPI Webhook (/webhook, X-Hub-Signature-256 verified)
  → MessageProcessor (deduplication + 24h window tracking)
  → ConversationFlow (PostgreSQL/SQLite persistent state machine)
  → MainBackendClient (integrates with Main BakeBridge Backend)
```

## Setup & Running Locally

1. **Create & activate virtual environment:**
   ```powershell
   cd d:\Bakery_Automation\backend
   python -m venv .venv
   .\.venv\Scripts\pip install -r requirements.txt
   ```
2. **Configure environment variables:**
   Copy `.env.example` to `.env` and fill in your Meta, Supabase, and Main Backend credentials.
   - **Mandatory for WhatsApp:** `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_API_VERSION`
   - **Optional for local dev:** `WHATSAPP_APP_SECRET`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `USE_MOCK_MAIN_BACKEND=true`
3. **Run the server:**
   ```powershell
   .\.venv\Scripts\uvicorn app.main:app --reload --port 8000
   ```
4. **Run tests:**
   ```powershell
   .\.venv\Scripts\pytest -v
   ```

## Main BakeBridge Backend Integration

Set `USE_MOCK_MAIN_BACKEND=false`, `MAIN_BACKEND_BASE_URL`, and `INTERNAL_API_KEY` in `.env` when connecting to the main BakeBridge backend.
