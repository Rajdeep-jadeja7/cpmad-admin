# BakeBridge — Admin Portal & Authentication Service

Secure administrator login, session verification, password reset, and initial protected dashboard for **BakeBridge**.

- **Admin Frontend (`frontend/`):** Flutter Web, Riverpod, Dio, GoRouter, `supabase_flutter` (`https://admin.bakebridge.shop`)
- **Backend API (`backend/`):** FastAPI, SQLAlchemy, Alembic, PyJWT (JWKS + HS256), Supabase PostgreSQL (`https://api.bakebridge.shop`)

---

## Project Structure

```text
admin-dashbord/
├── assets/                          # Brand logo & slider photography assets
├── backend/
│   ├── alembic/                     # Database migrations (admin_users, admin_audit_logs, RLS)
│   ├── api/index.py                 # Vercel Python serverless entrypoint
│   ├── app/
│   │   ├── api/                     # Dependencies & v1 auth/dashboard endpoints
│   │   ├── core/                    # Config & Supabase JWT verification (JWKS + HS256)
│   │   ├── db/                      # SQLAlchemy engine & session factory
│   │   ├── models/                  # AdminUser & AdminAuditLog ORM models
│   │   ├── schemas/                 # Pydantic request/response schemas
│   │   └── main.py                  # FastAPI app, restricted CORS & security headers
│   ├── scripts/provision_admin.py   # CLI to securely provision admin accounts
│   ├── tests/                       # Pytest API & JWT security suite
│   ├── .env.example
│   ├── requirements.txt
│   └── vercel.json
├── frontend/
│   ├── assets/images/               # Bundled web image assets
│   ├── lib/
│   │   ├── core/                    # Config, Nunito Sans theme, Dio interceptor, GoRouter
│   │   └── features/
│   │       ├── auth/                # Login split-screen, slider, forgot/reset password, Riverpod auth
│   │       └── dashboard/           # Protected initial dashboard placeholder
│   ├── test/                        # Flutter widget & auth flow tests
│   ├── .env.example
│   ├── pubspec.yaml
│   ├── vercel-build.sh
│   └── vercel.json
├── .gitignore
└── README.md
```

---

## 1. Supabase Configuration

1. **Disable Public Signups (Required):**
   - Open your Supabase Dashboard -> **Authentication** -> **Sign In / Providers**.
   - Under **User Signups**, turn **OFF** *"Allow new users to sign up"*.
2. **Configure Password Reset Redirect URLs & 2FA Email OTP Template:**
   - Open **Authentication** -> **URL Configuration**.
   - Set **Site URL** to `https://admin.bakebridge.shop` (or `http://localhost:8080` while developing locally).
   - Add **Redirect URLs**:
     - `http://localhost:8080/reset-password`
     - `https://admin.bakebridge.shop/reset-password`
   - Open **Authentication** -> **Email Templates** -> **Magic Link** and paste the HTML from [`backend/templates/supabase_magic_link_2fa.html`](backend/templates/supabase_magic_link_2fa.html) (which displays `{{ .Token }}` cleanly with BakeBridge branding so Step-2 2FA emails show the 6-digit OTP code).
   - For production reliability beyond Supabase's built-in ~2 emails/hour limit, configure custom SMTP (e.g., Resend or Gmail SMTP) under **Project Settings** -> **Authentication** -> **SMTP Settings**.
3. **Collect Required Credentials:**
   - `SUPABASE_URL` & `SUPABASE_ANON_KEY` (Project Settings -> API)
   - `SUPABASE_SERVICE_ROLE_KEY` (Project Settings -> API — **backend/CLI only, never expose to Flutter**)
   - `SUPABASE_JWT_SECRET` (optional if your project uses legacy HS256; modern projects using ES256/RS256 are verified automatically via JWKS)
   - `DATABASE_URL` (Project Settings -> Database -> Connection string, with `?sslmode=require`)

---

## 2. Backend Local Setup (`backend/`)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Edit `backend/.env` with your real Supabase credentials, then run migrations:

```powershell
alembic upgrade head
```

Provision your first administrator account (prompts securely for password):

```powershell
python scripts/provision_admin.py --email admin@bakebridge.shop --full-name "BakeBridge Owner" --role super_admin
```

Start the FastAPI backend locally:

```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run backend tests:

```powershell
pytest -v
```

---

## 3. Frontend Local Setup (`frontend/`)

```powershell
cd frontend
flutter config --enable-web
flutter pub get
copy .env.example .env
```

Edit `frontend/.env` with your `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `API_BASE_URL=http://localhost:8000`, and `APP_ORIGIN=http://localhost:8080`, then run Flutter Web on port `8080`:

```powershell
flutter run -d chrome --web-port=8080 --dart-define-from-file=.env
```

Run Flutter static analysis and widget tests:

```powershell
flutter analyze
flutter test
```

---

## 4. Independent Vercel Deployments

### Backend (`api.bakebridge.shop`)
1. Import the repository into Vercel with **Root Directory** set to `backend`.
2. Configure environment variables in Vercel Project Settings:
   - `ENVIRONMENT=production`
   - `DATABASE_URL`
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY`
   - `SUPABASE_SERVICE_ROLE_KEY`
   - `SUPABASE_JWT_SECRET` (if applicable)
   - `CORS_ORIGINS=https://admin.bakebridge.shop`
   - `ADMIN_APP_URL=https://admin.bakebridge.shop`
3. Attach custom domain `api.bakebridge.shop`. `backend/vercel.json` routes all requests to `api/index.py`.

### Frontend (`admin.bakebridge.shop`)
1. Import the repository into Vercel with **Root Directory** set to `frontend`.
2. Configure environment variables in Vercel Project Settings:
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY`
   - `API_BASE_URL=https://api.bakebridge.shop`
   - `APP_ORIGIN=https://admin.bakebridge.shop`
3. Attach custom domain `admin.bakebridge.shop`. `frontend/vercel.json` builds Flutter Web via `vercel-build.sh` and rewrites all routes to `/index.html` so direct navigation to `/dashboard`, `/forgot-password`, and `/reset-password` works after deployment.
