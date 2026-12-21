# BakeBridge Backend + WhatsApp Automation — Developer Handoff Guide

This guide is for the **BakeBridge maintainer** (running **Supabase PostgreSQL + Vercel FastAPI backend at `https://api.bakebridge.shop` + Flutter Web/PWA admin at `https://admin.bakebridge.shop`**).

Follow every section in order. Nothing is hidden or assumed.

---

## 1. Current Repository & Branch State

- **Branch:** `whatsapp-integration-clean` (branched from `main`, **never merged into `main`**)
- **Existing architecture preserved:** `backend/app/main.py` (`create_app()`), `backend/api/index.py`, `backend/vercel.json`, `backend/app/db/session.py`, `backend/app/core/config.py`, `backend/app/api/v1/auth.py`, `backend/app/api/v1/dashboard.py`, `backend/alembic/versions/0001_*`, `0002_*`, and the entire `frontend/` are **intact**.
- **What has been added:**
  - **Committed (`9137574` & `9badf4c`):** WhatsApp Cloud API module (`app/api/v1/whatsapp.py`, `app/core/whatsapp_security.py`, `app/models/conversation.py`, `app/models/custom_cake.py`, `app/services/*`, `app/utils/*`, `tests/test_whatsapp.py`), Alembic migration `0003_add_whatsapp_tables.py`, `alembic/env.py` update, `.gitignore` SQLite ignores, `pillow` & `pytest-asyncio` in `requirements.txt`.
  - **Added locally (NOT yet committed — commit & push before handing over the branch URL):**
    - `backend/alembic/versions/0004_add_bakery_tables.py`
    - `backend/app/models/bakery.py` (and updates to `models/__init__.py` & `models/conversation.py`)
    - `backend/app/api/v1/bakery.py` (registered in `app/api/v1/router.py`)
    - `backend/app/services/`: `category_service.py`, `product_service.py`, `customer_service.py`, `inventory_service.py`, `order_service.py`, `catalogue_importer.py`
    - Updated `backend/app/services/backend_client.py` (direct in-process calls to `ProductService`/`OrderService`) and `conversation_flow.py`
    - `backend/tests/test_bakery_api.py` (and updated `tests/test_whatsapp.py`)
    - `backend/HANDOFF.md` (this file)

> **Never commit:** `.env`, `.venv/`, `bakebridge.db`, or any `.db`/`.sqlite*` files. All of them are already excluded in `.gitignore`.

---

## 2. Final Architecture (Single Backend, Single Database)

```text
Customer WhatsApp
  -> Meta WhatsApp Cloud API
  -> HTTPS POST https://api.bakebridge.shop/api/v1/whatsapp/webhook
  -> Vercel Serverless (backend/api/index.py -> backend/app/main.py)
  -> app/api/v1/whatsapp.py (verifies X-Hub-Signature-256)
  -> MessageProcessor (deduplicates via webhook_events, updates 24h window)
  -> ConversationFlow (state stored in PostgreSQL conversations table)
  -> MainBackendClient (direct in-process calls to ProductService & OrderService)
  -> Supabase PostgreSQL (via app/db/session.py)
  -> Outbound REST call to Meta Graph API (replies, buttons, lists, templates)
  -> Supabase Storage (private bucket: custom-cake-images)

Flutter Admin PWA (https://admin.bakebridge.shop)
  -> HTTPS https://api.bakebridge.shop/api/v1/... (Bearer JWT + 2FA verified)
  -> Same FastAPI app & same Supabase PostgreSQL database
```

**Why this works cleanly on Vercel:**
- No second backend, no second SQLAlchemy `Base`, no persistent background worker, no in-memory session state.
- All conversation state and webhook deduplication live in Supabase PostgreSQL.

---

## 3. Must-Fix Items Found During Final Audit (Read Before Going Live!)

These items were verified by directly reading the code. Fix them before enabling live customer traffic on `https://api.bakebridge.shop`:

| Priority | File | Issue | Action Needed |
| :--- | :--- | :--- | :--- |
| **CRITICAL** | `app/api/v1/whatsapp.py` | `POST /api/v1/whatsapp/internal/order-status-changed` and `POST /api/v1/whatsapp/internal/quotation-created` currently have **no authentication**. | Protect both with `Depends(get_current_admin)` (for Flutter PWA calls) or an `X-Internal-API-Key` header check before going live. |
| **CRITICAL** | `alembic/versions/0003_*` & `0004_*` | Unlike `0001_create_admin_auth_tables.py`, the 13 new tables do **not** yet enable **Supabase RLS** or `REVOKE ALL FROM anon, authenticated`. | Add a migration (or run SQL in Supabase — see Section 4) to enable `ROW LEVEL SECURITY` and revoke `anon`/`authenticated` access so customer phone numbers, messages, and orders are not exposed via PostgREST. |
| **HIGH** | `app/services/conversation_flow.py` | When adding an item to the WhatsApp cart, `cart.append(...)` does **not** store `"weight"`. `backend_client.py` falls back to `"500 GM"`, so ordering a `1 KG`-only cake (like `GK-16` or `GK-31`) will raise `ValueError: Price not configured for GK-XX (500 GM)`. | Store `"weight": prod["weight"]` in `cart` (and later add a weight-picker step for multi-weight cakes). |
| **HIGH** | `app/core/config.py` / Vercel | If `WHATSAPP_APP_SECRET` is empty, `verify_webhook_signature()` **skips** HMAC signature validation. Also, `WHATSAPP_VERIFY_TOKEN` defaults to `"bakebridge_verify_token"`. | Always set a real `WHATSAPP_APP_SECRET` and a strong random `WHATSAPP_VERIFY_TOKEN` in Vercel. |
| **MEDIUM** | `app/services/backend_client.py` | `create_order_from_custom_cake()` currently returns a synthetic ID (`BB-C-XXXXXX`) instead of creating a real `orders` row. | Wire it to `OrderService.create_order()` (or a dedicated custom-cake order helper) once custom-cake billing is finalized. |
| **MEDIUM** | `app/services/conversation_flow.py` | Direct typed cake-code lookup (e.g., customer typing `GK-01`), PDF catalogue sending, and multi-weight selection buttons are **not** wired into `ConversationFlow` yet. (`ProductService.get_by_code()` and `MainBackendClient.get_product_by_code()` already exist.) | Wire them when ready. |
| **MEDIUM** | `app/services/supabase_storage.py` | If `SUPABASE_URL` or `SUPABASE_SERVICE_ROLE_KEY` is missing, uploads are silently simulated (only the path is stored in DB). | Ensure both env vars are set in Vercel and create the private bucket `custom-cake-images`. |
| **LOW** | `app/services/template_service.py` | 7 template names are marked `"approved": True` with language `"en"`. | Confirm each template's actual approval status, language code (`en` vs `en_US`), and body variable order in Meta Business Manager before sending outside the 24h window. |
| **LOW** | `app/core/config.py` & `.env.example` | `USE_MOCK_MAIN_BACKEND`, `MAIN_BACKEND_BASE_URL`, and `INTERNAL_API_KEY` are **unused** leftovers because `MainBackendClient` now calls `ProductService` and `OrderService` directly in-process. | Safe to leave empty or remove during cleanup. |
| **LOW** | `app/services/order_service.py` | `idempotency_key` is supported by `OrderService.create_order()`, but `ConversationFlow` doesn't pass one yet. | Pass a deterministic key (e.g., `wa:{conv.id}:{msg_id}`) when confirming orders. |

---

## 4. Supabase Setup (Database & Private Storage)

### Step 4.1 — Get the right PostgreSQL Connection String
- In **Supabase Dashboard → Project Settings → Database → Connection string**, use the **Session/Transaction Pooler** URI with `?sslmode=require` (recommended for Vercel serverless so cold starts do not exhaust DB connections).
- `config.py` automatically converts `postgres://` and `postgresql://` to `postgresql+psycopg://`.

### Step 4.2 — Run Alembic Migrations (in order)
Check the migration chain:
- `0001_admin_auth` *(existing)*
- `0002_admin_2fa` *(existing)*
- `0003_whatsapp_tables` *(new: `customers`, `conversations`, `messages`, `webhook_events`, `custom_cake_requests`, `custom_cake_images`, `support_tickets`)*
- `0004_bakery_tables` *(new: adds `alternate_phone`, `address`, `email` to `customers` + creates `categories`, `products`, `product_variants`, `inventory_transactions`, `orders`, `order_items`)*

Run from `backend/` against your **staging/target Supabase DB** (take a backup first!):
```powershell
cd backend
.\.venv\Scripts\alembic current
.\.venv\Scripts\alembic upgrade head
```

> **Note for local SQLite:** `0001` and `0002` contain PostgreSQL-only RLS SQL (`ALTER TABLE ... ENABLE ROW LEVEL SECURITY`), so full `alembic upgrade head` from scratch only works on **PostgreSQL** (Supabase). `0003` and `0004` were tested cleanly on SQLite after stamping `0002_admin_2fa`, and use portable SQLAlchemy types for PostgreSQL.

### Step 4.3 — Enable Row Level Security (RLS) on All New Tables
Because FastAPI connects as the backend DB role and Supabase exposes `public.*` via PostgREST, run this in **Supabase SQL Editor** (or wrap it in a `0005` Alembic migration):

```sql
DO $$
DECLARE
    tbl TEXT;
    tables TEXT[] := ARRAY[
        'customers', 'conversations', 'messages', 'webhook_events',
        'custom_cake_requests', 'custom_cake_images', 'support_tickets',
        'categories', 'products', 'product_variants',
        'inventory_transactions', 'orders', 'order_items'
    ];
BEGIN
    FOREACH tbl IN ARRAY tables LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY;', tbl);
        EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY;', tbl);
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
            EXECUTE format('REVOKE ALL ON TABLE public.%I FROM anon;', tbl);
        END IF;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
            EXECUTE format('REVOKE ALL ON TABLE public.%I FROM authenticated;', tbl);
        END IF;
    END LOOP;
END
$$;
```

### Step 4.4 — Create Private Storage Bucket
1. Go to **Supabase Dashboard → Storage → New bucket**.
2. Name: `custom-cake-images` *(or match `SUPABASE_STORAGE_BUCKET`)*.
3. **Public bucket:** **OFF (Private)** — customer reference photos should never be public.
4. Images are uploaded using `SUPABASE_SERVICE_ROLE_KEY` (server-side only; never put this key in Flutter!).

---

## 5. Vercel Environment Variables (`api.bakebridge.shop`)

Set these in **Vercel Project → Settings → Environment Variables** (never commit secrets to Git):

| Variable | Status | Description / Example |
| :--- | :--- | :--- |
| `DATABASE_URL` | Already exists | Supabase PostgreSQL pooler URI (`?sslmode=require`) |
| `SUPABASE_URL` | Already exists | `https://<project-ref>.supabase.co` |
| `SUPABASE_ANON_KEY` | Already exists | Existing Supabase anon key |
| `SUPABASE_SERVICE_ROLE_KEY` | Already exists | Server-side only (also used for private Storage uploads) |
| `SUPABASE_JWT_SECRET` | Already exists | Optional if using asymmetric JWKS |
| `SUPABASE_JWT_AUDIENCE` | Already exists | `authenticated` |
| `CORS_ORIGINS` | Already exists | `https://admin.bakebridge.shop` (plus localhost for dev) |
| `ADMIN_APP_URL` | Already exists | `https://admin.bakebridge.shop` (used to build custom-cake form links) |
| `ENVIRONMENT` | Already exists | `production` |
| `WHATSAPP_VERIFY_TOKEN` | **Required (New)** | Strong random secret you choose; paste exact same value into Meta |
| `WHATSAPP_ACCESS_TOKEN` | **Required (New)** | Permanent **System User** token from Meta Business Settings (temp tokens expire every 24h) |
| `WHATSAPP_PHONE_NUMBER_ID` | **Required (New)** | From Meta App → WhatsApp → API Setup |
| `WHATSAPP_API_VERSION` | **Required (New)** | Supported Graph API version (e.g., `v21.0` or the version shown in your Meta App curl example) |
| `WHATSAPP_APP_SECRET` | **Required (New)** | From Meta App → App Settings → Basic (enables `X-Hub-Signature-256` verification) |
| `WHATSAPP_BUSINESS_ACCOUNT_ID` | Recommended (New) | Your WABA ID |
| `SUPABASE_STORAGE_BUCKET` | Recommended (New) | `custom-cake-images` (default in code) |
| `USE_MOCK_MAIN_BACKEND` | Unused (Legacy) | Ignored by current code — can be omitted |
| `MAIN_BACKEND_BASE_URL` | Unused (Legacy) | Ignored by current code — can be omitted |
| `INTERNAL_API_KEY` | Unused (Legacy) | Not yet enforced in `whatsapp.py` — wire it up if calling `/internal/*` server-to-server |

> **Bundle size check:** `pillow>=11.0.0,<14.0.0` was added to `backend/requirements.txt` for verifying actual image bytes before uploading to Supabase. After deploying a Vercel preview, verify the deployment succeeds within Vercel's serverless size limit.

---

## 6. Meta WhatsApp Cloud API Setup

Do this **after** deploying the branch to Vercel (or use a temporary `cloudflared` tunnel for local testing):

1. **Generate a Permanent Token (for production):**
   - Meta Business Settings → **Users → System Users** → Create Admin System User → Assign your WhatsApp App & WABA → Generate token with `whatsapp_business_messaging` and `whatsapp_business_management`.
2. **Configure Webhook:**
   - Meta Developer Dashboard → Your App → **WhatsApp → Configuration → Webhook → Edit**:
     - **Callback URL:** `https://api.bakebridge.shop/api/v1/whatsapp/webhook`
     - **Verify Token:** Exact value of `WHATSAPP_VERIFY_TOKEN` in Vercel.
   - Click **Verify and Save**.
3. **Subscribe to `messages` field:**
   - Under **Webhook fields**, toggle **`messages`** to **Subscribed**.
4. **CRITICAL — Subscribe your WABA to your App (otherwise real messages only show in "Check test webhooks" and never hit your server!):**
   ```powershell
   Invoke-RestMethod -Method Post `
     -Uri "https://graph.facebook.com/<WHATSAPP_API_VERSION>/<YOUR_WABA_ID>/subscribed_apps" `
     -Headers @{ Authorization = "Bearer <YOUR_ACCESS_TOKEN>" }
   ```
   Confirm the response is `success: True`.
5. **Test Recipients (while in Meta Development/Test mode):**
   - Add test phone numbers under **WhatsApp → API Setup → To** and verify with OTP. Once you attach your live business phone number and publish the app, any customer can message it.

---

## 7. Importing the 13-Page Cake Catalogue

The catalogue importer (`backend/app/services/catalogue_importer.py`) contains **152 scanned entries → 150 unique product codes (`GK-01` to `GK-151`)**:
- **Missing from PDF (not fabricated):** `GK-88`
- **Multi-weight codes (stored as 1 `Product` with 2 `ProductVariant` rows, flagged in `review_notes`):**
  - `GK-89` (`2 KG` and `3 KG`, page 6)
  - `GK-124` (`3 KG` and `5 KG`, page 9)
- **Safety defaults:** Every imported product has `name=None`, `price=None`, `is_active=False`, `needs_review=True`, and `catalogue_page=<page>`. Handwritten prices from the scan are **intentionally NOT treated as confirmed prices**.
- **Idempotent:** Safe to run more than once; existing codes are skipped (`created_products: 0`).

**How to run the import (after migrations `0003` + `0004`):**
- Call `POST https://api.bakebridge.shop/api/v1/products/import-catalogue` with an authenticated Admin Bearer token (after completing 2FA login).
- Then, for any cake you want visible on WhatsApp, update its `name`, `category_id`, `image_url`, set confirmed `price` on its `product_variants` row, and set `is_active=true` and `needs_review=false`. *(Note: A variant-price update API endpoint is not implemented yet — either add `PATCH /api/v1/products/{id}/variants/{variant_id}` or update prices in Supabase Table Editor for initial testing.)*

---

## 8. Complete API Endpoint Reference (Prefix: `/api/v1`)

| Group | Method & Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| Health | `GET /`, `GET /health`, `GET /api/v1/health` | Public | Server health check |
| Auth | `POST /auth/2fa/start`, `POST /auth/2fa/complete`, `GET /auth/me`, `POST /auth/verify-session`, `POST /auth/logout` | Existing | Admin login & 2FA |
| Dashboard | `GET /dashboard/summary` | Admin | Existing dashboard summary |
| Categories | `GET /categories` | Public | List categories (`?include_inactive=true`) |
| Categories | `POST /categories`, `PUT /categories/{id}` | Admin | Create / update / deactivate category |
| Products | `GET /products`, `GET /products/{id}` | Public | List/get products (`?active_only=true&featured_only=false`) |
| Products | `POST /products`, `PUT /products/{id}`, `DELETE /products/{id}` | Admin | Create / update / deactivate product |
| Products | `POST /products/import-catalogue` | Admin | Idempotent import of 150 GK-* codes |
| Customers | `GET /customers`, `GET /customers/{id}`, `POST /customers` | Admin | Manage shared customers |
| Orders | `GET /orders`, `GET /orders/{id}`, `POST /orders` | Admin | View & create orders (server-side pricing) |
| Orders | `PATCH /orders/{id}/status`, `POST /orders/{id}/cancel` | Admin | Validated status transitions & cancel |
| Inventory | `GET /inventory`, `GET /inventory/{product_id}`, `PATCH /inventory/{product_id}` | Admin | Check & adjust variant stock |
| WhatsApp | `GET /whatsapp/webhook` | Meta Verify Token | Webhook handshake |
| WhatsApp | `POST /whatsapp/webhook` | `X-Hub-Signature-256` | Inbound messages & delivery statuses |
| WhatsApp | `POST /whatsapp/internal/order-status-changed` | **Add Auth!** | Notify customer when order status changes |
| WhatsApp | `POST /whatsapp/internal/quotation-created` | **Add Auth!** | Send custom-cake Accept/Reject quote on WhatsApp |

---

## 9. How to Test Everything (4 Stages)

### Stage 1 — Automated Unit & Integration Tests (No Internet / No Real Tokens)
```powershell
cd backend
.\.venv\Scripts\python -m pytest -v
```
Expected: **15 passed, 0 failed**:
- `tests/test_auth_api.py` (8 tests — existing Admin Auth, JWT, 2FA, CORS)
- `tests/test_bakery_api.py` (3 tests — variants, idempotent catalogue import, server-side pricing/stock/status transitions)
- `tests/test_whatsapp.py` (4 tests — webhook verify, invalid token, HMAC signature, full WhatsApp order flow on an isolated SQLite DB)

### Stage 2 — Local API Smoke Test (Swagger UI)
1. Copy `backend/.env.example` to `backend/.env` and fill in your dev credentials.
2. Start FastAPI (make sure `ENVIRONMENT=development` so `/docs` is enabled):
   ```powershell
   cd backend
   .\.venv\Scripts\uvicorn app.main:app --reload --port 8000
   ```
3. Open `http://127.0.0.1:8000/health` → `{"status":"ok","service":"bakebridge-admin-api"}`.
4. Open `http://127.0.0.1:8000/docs` to test endpoints interactively.

### Stage 3 — Local End-to-End WhatsApp Test (Before Deploying)
1. Keep `uvicorn` running on port `8000`.
2. In a second terminal, start a temporary HTTPS tunnel:
   ```powershell
   cloudflared tunnel --url http://localhost:8000
   ```
   *(If `cloudflared` is not on PATH on Windows: `& "C:\Program Files (x86)\cloudflared\cloudflared.exe" tunnel --url http://localhost:8000`)*
3. Set Meta Webhook Callback URL to `https://<random>.trycloudflare.com/api/v1/whatsapp/webhook` (note the `/api/v1` prefix!) and verify token to `WHATSAPP_VERIFY_TOKEN`.
4. Make sure you ran the `subscribed_apps` call (Section 6, Step 4).
5. **Important:** Seed at least **one active, priced product** (`is_active=True`, `price` set, `500 GM` variant until the cart-weight fix is applied) before tapping **Browse Products** on WhatsApp!
6. On your phone, send **`Hi`** to your Meta test number and test:
   - **Browse Products → Select cake → Quantity → Pickup/Delivery → Time/Address → Confirm Order** (verify row appears in `orders` and `order_items`).
   - **Track My Order** → enter the returned `order_number`.
   - **Cancel My Order** → enter the `order_number`.
   - **Custom Cake** → send a photo (verify row in `custom_cake_requests` & `custom_cake_images`, and file in Supabase Storage `custom-cake-images/requests/`).
   - **Contact Support** → send a message (verify `support_tickets` row & `human_handoff=true`), then send **`menu`** to reactivate the bot.
   - **Order Status / Quote Notifications** → call `/api/v1/whatsapp/internal/order-status-changed` and `/api/v1/whatsapp/internal/quotation-created` via `/docs`.

### Stage 4 — Post-Deploy Smoke Test (Production / Vercel Preview)
1. **Health:** `GET https://api.bakebridge.shop/api/v1/health` → `200 OK`
2. **Webhook Verification (valid):**
   ```powershell
   curl.exe -i "https://api.bakebridge.shop/api/v1/whatsapp/webhook?hub.mode=subscribe&hub.verify_token=<YOUR_TOKEN>&hub.challenge=12345"
   ```
   Expected: `HTTP/1.1 200 OK` with body `12345`.
3. **Webhook Verification (invalid):** Change token → expected `403 Forbidden`.
4. **Signature Rejection:**
   ```powershell
   curl.exe -i -X POST "https://api.bakebridge.shop/api/v1/whatsapp/webhook" -H "Content-Type: application/json" -H "X-Hub-Signature-256: sha256=invalid" -d "{}"
   ```
   Expected: `403 Forbidden` *(confirms `WHATSAPP_APP_SECRET` is active!)*.
5. **Admin Auth Unchanged:** Log in on `https://admin.bakebridge.shop` and verify 2FA + `/api/v1/dashboard/summary` still work.
6. **Real WhatsApp Chat:** Send `Hi` from an allowed test phone number and verify reply arrives within ~2–3 seconds and rows appear in Supabase (`customers`, `conversations`, `messages`, `webhook_events`).

---

## 10. Troubleshooting Quick Reference

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| `404 Not Found` on `/api/v1/whatsapp/webhook` | Using old `main` deployment or missing `/api/v1` prefix | Deploy the integrated branch to Vercel and confirm exact URL `/api/v1/whatsapp/webhook` |
| `403 Invalid verify token` | `WHATSAPP_VERIFY_TOKEN` mismatch | Make Meta Dashboard token and Vercel/local `.env` match exactly |
| `403 Invalid webhook signature` | Wrong `WHATSAPP_APP_SECRET` | Copy App Secret from Meta **App Settings → Basic** |
| `WhatsApp API error 401` | Expired/invalid `WHATSAPP_ACCESS_TOKEN` | Temp token expired after 24h; generate a fresh token or System User token |
| `400 (#131030) Recipient phone number not in allowed list` | Test mode recipient missing (or Meta sample button uses fake number `16315551181`) | Add your phone under **API Setup → To** |
| `"Hi"` appears in Meta **Check test webhooks** but NOT in server logs | WABA not subscribed to App | Run the `POST .../subscribed_apps` command from Section 6 Step 4 |
| `Price not configured for GK-XX (500 GM)` | Cart didn't save selected weight | Apply the `conversation_flow.py` weight fix from Section 3 |
| Bot stays silent after **Contact Support** | `conversations.human_handoff = true` | Type `menu`, `hi`, `hello`, `restart`, or `start` to resume bot |
| Custom cake image not in Supabase | `SUPABASE_URL` / `SUPABASE_SERVICE_ROLE_KEY` unset | Set both in env and verify private bucket `custom-cake-images` exists |

---

## 11. Next Steps for Flutter PWA (`https://admin.bakebridge.shop`)

The Flutter frontend has **not** been modified yet. Screens to connect against these endpoints:
1. **Catalogue & Products:** Review imported `GK-*` items (`?active_only=false`), assign category, name, image, variant prices, and toggle `is_active`.
2. **Inventory:** View/adjust `product_variants` stock and availability.
3. **Orders:** List incoming WhatsApp orders (`order_source="whatsapp"`), update status (`PATCH /orders/{id}/status`), and trigger `/whatsapp/internal/order-status-changed`.
4. **Customers & Support:** View `customers` and `support_tickets`.
5. **Custom Cake Form Route:** Implement `https://admin.bakebridge.shop/custom-cake/{request_code}` (the link the bot sends after receiving a customer photo), plus an admin screen to view the signed image URL and submit a quote triggering `/whatsapp/internal/quotation-created`.
