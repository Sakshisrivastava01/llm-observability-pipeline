# COSTLENSE — FINAL REMAINING WORK SECURITY AUDIT

**Repository Verified:** `C:\LLMProject` (note: active IDE workspace `d:\llm-observability-dashboard\llm-observability` contains only an untracked standalone frontend snapshot without `.git` or backend)  
**Branch:** `security-remediation`  
**Audit Date:** December 15, 2026  
**Auditor Role:** Principal Application Security Engineer & DevSecOps Architect  
**Scope:** Read-only verification of Stage 1 & Stage 2 remediations, uncommitted working-tree changes, backend/frontend controls, secret hygiene, TLS, and deployment configuration.

---

## 1. EXECUTIVE SUMMARY & BASELINE VERIFICATION

### 1.1 Git Status & Branch State (`C:\LLMProject`)
- **Current Branch:** `security-remediation` (remotes: `origin/main`, `origin/develop`, `origin/feature/platform-enhancements`).
- **Latest Commits:** `e775e8a`, `07918be`, `46846e3`, `23dfb34`, `fa68f7b`.
- **Working Tree State (Uncommitted):**
  - Staged deletion (`D` in index): `frontend/.env.production` (not yet committed, so it still exists in `HEAD` and Git history).
  - 22 modified tracked files covering Stage 1/2 changes (`config.py`, `session.py`, `endpoints.py`, `.env.example`, `backend/.env.example`, `.gitignore`, `docker-compose.yml`) **plus** partial uncommitted Stage 3+ changes (`jwt.py`, `rate_limiter.py`, `auth_repository.py`, `auth.py`, `schemas/auth.py`, `telemetry_service.py`, `main.py`, `trace.py`, `span.py`, `frontend/src/App.jsx`, `frontend/src/api/client.js`, `frontend/src/store/index.js`).
  - Untracked security/migration/test files: `backend/alembic/versions/49ed6f2079b9_add_refresh_tokens.py`, `backend/alembic/versions/c0e8a1fb474f_add_indexes.py`, `backend/app/core/secure_headers.py`, `backend/app/db/models/refresh_token.py`, `backend/app/services/ai_telemetry.py`, `backend/tests/test_config_security.py`, `backend/tests/test_database_tls.py`, `backend/tests/test_security.py`, `docs/security/STAGE_1_AND_2_REMEDIATION_REPORT.md`.

### 1.2 Automated Verification Results (Observed)
| Check | Command / Tool | Result |
|---|---|---|
| Backend Test Suite | `C:\LLMProject\venv\Scripts\python.exe -m pytest -v` (from `C:\LLMProject\backend`) | **36 passed in 12.93s** (0 failed, 0 skipped) |
| Ruff Lint | `.\venv\Scripts\ruff.exe check backend` | **Passed** (0 errors) |
| Ruff Format | `.\venv\Scripts\ruff.exe format --check backend` | **Passed** (80 files already formatted) |
| MyPy Strict Type Check | `.\venv\Scripts\python.exe -m mypy --config-file pyproject.toml --explicit-package-bases backend/app` | **Passed** (0 issues across 62 source files) |
| Frontend ESLint | `npm run lint` (from `C:\LLMProject\frontend`) | **Passed** (0 warnings, 0 errors) |
| Gitleaks CLI Scan | `Get-Command gitleaks` / Chocolatey check | **Not Executed (`gitleaks` binary not installed locally)** |

### 1.3 Credential & Git History Scan Summary (Non-Exposing)
Because `gitleaks` is not installed in the local environment, a read-only non-exposing Python regex scan was executed across tracked files and all 60 commits in `git rev-list --all`:
- **Tracked Working Tree Files:** No real SendGrid, Resend, OpenAI, or production JWT keys remain in `.env.example` or `backend/.env.example`. Template placeholders remain in `.env.example:12` and `backend/.env.example:9`, and local-dev defaults remain in `backend/alembic.ini:3`, `backend/app/core/config.py:10`, and `docker-compose.yml:28,31-32`. Because `frontend/.env.production` deletion is only staged, it remains in `HEAD`. Untracked `.env`, `backend/.env`, `frontend/.env`, and `frontend/.env.production` exist locally on disk (ignored by `.gitignore`; values were not read).
- **Git History (60 commits):** Exposed historical credentials are **still present** in Git history across commits `8acc909`, `9a6a756`, `9b53c1a`, `ad91851`, `aebf6c7`, `c7c6139`, `e867934` (plus `7e74ff3`, `b0edc7a`, `fa68f7b`, `23dfb34` documented in Stage 1/2). History rewrite has **not** been executed and must remain deferred until explicit user approval and full provider credential rotation.

### 1.4 Production Configuration & Database TLS Status
- **Verified Fixed in App Runtime:** `backend/app/db/session.py:11-83` enforces `ssl.CERT_REQUIRED`, `check_hostname = True`, and optional `SSL_CA_CERT` loading whenever `ENVIRONMENT == "production"` or `ssl=require` is in `DATABASE_URL`. `backend/app/core/config.py:44-73` enforces >=32-char non-default `JWT_SECRET_KEY` and validates `ADMIN_SECRET_KEY` if non-empty in production.
- **Remaining Production Config & TLS Gaps:** See Findings **F-07**, **F-11**, **F-13**, and **F-15** below (Alembic migrations omit strict SSL context, `DATABASE_URL` / `OPENAI_API_KEY` / `CORS_ORIGINS` are unvalidated in production, and `render.yaml` is missing `ADMIN_SECRET_KEY`, `CORS_ORIGINS`, and `SSL_CA_CERT`).

---

## 2. SECURITY FINDINGS REGISTER

### F-01: Unauthenticated Telemetry Ingestion (`POST /api/v1/traces`)
- **Severity:** Critical
- **Exact File and Location:**
  - `C:\LLMProject\backend\app\api\v1\endpoints.py:329-339` (`ingest_trace`)
  - `C:\LLMProject\backend\app\api\v1\endpoints.py:1670-1686` (`exempt_paths` loop exempting `POST /traces`)
  - `C:\LLMProject\backend\app\sdk\collector.py:18-28` (`TelemetryCollector.submit_trace`)
- **Root Cause:** `POST /traces` is explicitly bypassed in the router-level `get_current_user` dependency loop (`exempt_paths` includes `"/traces"` when `"POST"` is in `route.methods`), and no API key, HMAC signature, or ingestion token authentication is enforced. The SDK `TelemetryCollector` sends requests without any `Authorization` or `X-API-Key` header.
- **Exploitability:** Any unauthenticated external client can flood `POST /api/v1/traces` with forged traces, fabricated token/cost metrics, malicious prompts/outputs, and inflated latency/cost values—poisoning analytics dashboards, triggering false regression/cost alerts, and causing database storage exhaustion.
- **Recommended Remediation:**
  1. Introduce scoped, hashed project/tenant ingestion API keys (e.g., `api_keys` table storing SHA-256 key hash, prefix, `user_id`/`tenant_id`, scopes, `revoked_at`, `last_used_at`) or require an authenticated `get_current_user` / `get_ingestion_principal` dependency on `POST /api/v1/traces`.
  2. Remove `"/traces"` from unauthenticated `exempt_paths` once SDK/clients authenticate with `X-API-Key` or Bearer JWT.
  3. Update `TelemetryCollector.submit_trace` to attach a configured `TELEMETRY_API_KEY` header and enforce payload size/span count bounds.
- **Required Tests:**
  - Unauthenticated `POST /api/v1/traces` returns `401 Unauthorized`.
  - Invalid or revoked `X-API-Key` returns `401`/`403`.
  - Valid `X-API-Key` or authenticated JWT succeeds (`201 Created`) and binds the ingested trace to the authenticated principal/tenant.
- **Verification Status:** Verified Present (Confirmed via code inspection of `endpoints.py:1670-1686` and `collector.py:18-28`).

---

### F-02: Missing Multi-Tenant / Ownership Isolation & RBAC (IDOR / Cross-Tenant Exposure)
- **Severity:** Critical
- **Exact File and Location:**
  - `C:\LLMProject\backend\app\models\trace.py:14-41` (`Trace`)
  - `C:\LLMProject\backend\app\models\span.py:13-53` (`Span`)
  - `C:\LLMProject\backend\app\models\alert.py:9-23` (`Alert`)
  - `C:\LLMProject\backend\app\models\evaluation.py:13-42` (`Evaluation`)
  - `C:\LLMProject\backend\app\models\pricing.py:6-21` (`ModelPricing`)
  - `C:\LLMProject\backend\app\db\models\user.py:9-28` (`User` — no `role` / `is_admin` / `tenant_id`)
  - `C:\LLMProject\backend\app\api\v1\endpoints.py:341-1571` (all read/write/export/pricing/alert/analytics routes)
  - `C:\LLMProject\backend\app\services\analytics_service.py:8-92`
- **Root Cause:** Core domain tables (`trace`, `span`, `alert`, `evaluation`, `model_pricing`) lack `owner_id` / `tenant_id` foreign keys, and `User` lacks role/privilege attributes. All endpoints authenticate only identity (`get_current_user` is attached via router loop, and route handlers do not even receive `current_user`) and query global tables across all users.
- **Exploitability:** Because self-registration (`POST /api/v1/auth/register`) is publicly open, any newly registered user can read and export all other users' prompts, LLM responses, costs, and evaluations (`GET /traces`, `GET /traces/{trace_id}`, `GET /traces/export`, `GET /evaluations/export`), resolve/acknowledge other tenants' alerts (`POST /alerts/{id}/acknowledge`, `PATCH /alerts/{id}/resolve`), and overwrite global model pricing (`POST /pricing`) to corrupt cost calculations platform-wide.
- **Recommended Remediation:**
  1. Add `tenant_id` / `owner_id` (and Alembic migration with backfill strategy) to `Trace`, `Alert`, `Evaluation`, and tenant-scoped `ModelPricing` (or restrict global `ModelPricing` writes to `admin` role).
  2. Add `role` (e.g., `member`, `admin`) to `User` and enforce `require_admin` on administrative/global configuration endpoints (`POST /pricing`, `/health/diagnostics`).
  3. Enforce `owner_id == current_user.id` (or `tenant_id == current_user.tenant_id`) in every repository query (`TraceRepository`, `AlertRepository`, `EvaluationRepository`, `AnalyticsService`, `AdvancedAnalyticsService`, and `endpoints.py`).
- **Required Tests:**
  - Two distinct users (`user_a`, `user_b`): `user_b` cannot list, view (`404`/`403`), evaluate, or export `user_a`'s traces, evaluations, or alerts.
  - Non-admin user receives `403 Forbidden` on `POST /api/v1/pricing` and diagnostic endpoints.
- **Verification Status:** Verified Present (Confirmed via model, repository, service, and endpoint inspection).

---

### F-03: Broken Auth Exemption on `/auth/refresh` & `/auth/logout` + Plaintext Refresh Token Storage & Missing `type` Claim Enforcement
- **Severity:** Critical
- **Exact File and Location:**
  - `C:\LLMProject\backend\app\api\v1\endpoints.py:1670-1686` (`exempt_paths`)
  - `C:\LLMProject\backend\app\core\security.py:33-59` (`get_current_user`)
  - `C:\LLMProject\backend\app\core\jwt.py:8-48` (`ACCESS_TOKEN_EXPIRE_HOURS`, `create_refresh_token`, `decode_access_token`)
  - `C:\LLMProject\backend\app\db\models\refresh_token.py:19-21` (`RefreshToken.token`)
  - `C:\LLMProject\backend\app\routers\auth.py:77-202` (`login`, `refresh`, `logout`)
- **Root Cause:**
  1. `/auth/refresh` and `/auth/logout` are omitted from `exempt_paths` in `endpoints.py:1670-1678`, forcing `Depends(get_current_user)` (which requires a valid non-expired Bearer access token) on refresh and logout endpoints. `test_jwt_cookie_refresh_and_logout` passed only because the `client` fixture in `conftest.py:70` injects an unexpired Bearer token header.
  2. `get_current_user` (`security.py:44-47`) never checks that the JWT does not carry `"type": "refresh"`, allowing a refresh token JWT to be used directly as a Bearer access token.
  3. `RefreshToken.token` stores the raw JWT string in plaintext in PostgreSQL rather than a cryptographic hash (SHA-256), and `refresh()` does not verify the JWT signature or revoke the entire token family upon reuse of an already-revoked token.
  4. `ACCESS_TOKEN_EXPIRE_HOURS = 24` (`jwt.py:9`) is overly long now that refresh rotation exists, and `secure=request.url.scheme == "https"` (`auth.py:97, 170, 199`) can evaluate to `False` behind TLS-terminating reverse proxies (Render) without `ProxyHeadersMiddleware` or environment-based enforcement.
- **Exploitability:** In production, once an access token expires, silent refresh fails with `401`, breaking user sessions; conversely, a leaked `refresh_token` can be accepted directly as an `Authorization: Bearer` access token, and a database read leak exposes valid live refresh tokens. Missing `Secure` cookie flag behind a proxy allows cookie interception over plaintext HTTP.
- **Recommended Remediation:**
  1. Add `/auth/refresh` and `/auth/logout` to `exempt_paths` in `endpoints.py`.
  2. Add `"type": "access"` to access tokens and reject any token in `verify_token`/`get_current_user` where `payload.get("type") != "access"`. Reduce access token TTL to `15-30` minutes.
  3. Hash refresh tokens with SHA-256 before storing/querying `RefreshToken.token_hash`; verify JWT signature and `"type": "refresh"` in `/auth/refresh`; implement token-family/user revocation on reuse of a revoked refresh token.
  4. Set `secure=settings.ENVIRONMENT.lower() == "production" or request.url.scheme == "https"` and configure `ProxyHeadersMiddleware` for trusted proxies.
- **Required Tests:**
  - `POST /api/v1/auth/refresh` succeeds with valid `refresh_token` cookie and **no** (or expired) `Authorization` header.
  - Presenting a refresh token as `Authorization: Bearer <refresh_token>` to `/api/v1/auth/me` returns `401`.
  - Replaying a rotated/revoked refresh token revokes active refresh tokens for that user and returns `401`.
- **Verification Status:** Verified Present (Confirmed in `endpoints.py`, `security.py`, `jwt.py`, `auth.py`, and `conftest.py`).

---

### F-04: Plaintext API Keys & Service Role Secrets Stored in Browser `localStorage`
- **Severity:** Critical
- **Exact File and Location:**
  - `C:\LLMProject\frontend\src\pages\Settings.jsx:53-93, 100-119`
- **Root Cause:** `Settings.jsx` stores `openaiKey`, `supabaseUrl`, `supabaseKey` (Supabase Service Key), `slackWebhook`, and `sendgridKey` directly in `localStorage.getItem('llm_center_settings')` / `localStorage.setItem('llm_center_settings', JSON.stringify(cfg))` in plaintext, while displaying the misleading UI subtitle `"Stored encrypted — never logged"` (`Settings.jsx:101`).
- **Exploitability:** Any XSS vulnerability, malicious third-party script, or compromised browser extension can read `localStorage['llm_center_settings']` and exfiltrate the user's OpenAI key, SendGrid key, Slack webhook, and Supabase service-role key (granting full database bypass).
- **Recommended Remediation:**
  1. Never store third-party provider secrets (`openaiKey`, `supabaseKey`, `sendgridKey`, `slackWebhook`) in `localStorage` or browser storage.
  2. Create authenticated server-side settings endpoints (`GET/PUT /api/v1/settings`) that encrypt secrets at rest using envelope/Fernet/KMS encryption (`SETTINGS_ENCRYPTION_KEY`) and return only masked indicators (e.g., `sk-••••1234`, `is_configured: true`) to the frontend.
  3. Update `Settings.jsx` so secret fields are write-only inputs (cleared after submit) and remove the misleading claim until server-side encryption is active.
- **Required Tests:**
  - Frontend test verifying `localStorage` never contains `openaiKey`, `supabaseKey`, `sendgridKey`, or `slackWebhook` keys/values after save.
  - Backend tests verifying secrets are encrypted in DB and masked in `GET /api/v1/settings` responses.
- **Verification Status:** Verified Present (`Settings.jsx:54, 90`).

---

### F-05: OTP Cryptographic Weakness, Plaintext Storage, Missing Attempt Lockout, & Plaintext OTP Exposure in Logs/URLs
- **Severity:** High
- **Exact File and Location:**
  - `C:\LLMProject\backend\app\routers\auth.py:1, 216, 238-266` (`forgot_password`, `reset_password`)
  - `C:\LLMProject\backend\app\db\models\password_reset.py:19` (`PasswordResetToken.otp`)
  - `C:\LLMProject\backend\app\repositories\auth_repository.py:26-39`
  - `C:\LLMProject\backend\app\services\email_service.py:9-18`
  - `C:\LLMProject\frontend\src\pages\Signup.jsx:381-403` (`handleVerifyOtp`)
- **Root Cause:**
  1. `auth.py:216` generates the 6-digit OTP using Python's non-cryptographic `random.randint(100000, 999999)`.
  2. `PasswordResetToken.otp` stores the OTP in plaintext (`password_reset.py:19`) and has no `failed_attempts` / lockout column.
  3. `auth.py:248` compares `token.expires_at < now` without normalizing naive datetimes (unlike `refresh()`).
  4. `email_service.py:9-13` logs the plaintext `otp=otp` in warning logs when `SENDGRID_API_KEY` is unset, and `email_service.py:17` embeds the raw OTP in a query string (`?token={otp}`).
  5. `frontend/src/pages/Signup.jsx:381-403` performs a `// Simulated OTP verification` client-side timeout that logs in without verifying any OTP on the backend.
- **Exploitability:** Plaintext OTPs in logs or DB allow internal/log readers to take over accounts; non-CSPRNG RNG and lack of per-token attempt lockout allow brute-forcing 6-digit OTPs across distributed IPs or multiple requests; query-string OTPs leak via browser history and `Referer` headers; signup OTP UI provides no actual verification.
- **Recommended Remediation:**
  1. Generate OTPs via `secrets.randbelow(900000) + 100000` (or `f"{secrets.randbelow(1_000_000):06d}"`).
  2. Store an HMAC-SHA256 hash (`hmac.new(settings.JWT_SECRET_KEY.encode(), otp.encode(), hashlib.sha256).hexdigest()`) in `password_reset_tokens` and compare via `hmac.compare_digest`.
  3. Add `attempts` (max 5) and `locked_until` / auto-invalidate token after 5 failed attempts; normalize timezone awareness on `expires_at`.
  4. Remove `otp=otp` from `email_service.py` logs and remove raw OTP from reset URL query strings (instruct user to enter OTP in form, or use a separate high-entropy 32-byte URL-safe token via POST body/fragment).
  5. Either remove the fake OTP step in `Signup.jsx` or back it with a real server-side email verification endpoint.
- **Required Tests:**
  - Unit tests verifying `secrets` usage, hashed OTP in DB (plaintext OTP not stored), and token invalidation after 5 failed OTP attempts.
  - Log capture test confirming `send_password_reset_email` never logs the OTP string.
- **Verification Status:** Verified Present (Confirmed in `auth.py`, `password_reset.py`, `email_service.py`, `Signup.jsx`).

---

### F-06: SSRF & Unvalidated Outbound Provider URLs + Diagnostic Endpoint Leakage
- **Severity:** High
- **Exact File and Location:**
  - `C:\LLMProject\backend\app\core\config.py:14-15` (`OPENAI_API_BASE`, `OLLAMA_API_BASE`)
  - `C:\LLMProject\backend\app\providers\openai.py:12, 37`
  - `C:\LLMProject\backend\app\providers\ollama.py:12, 31`
  - `C:\LLMProject\backend\app\api\v1\endpoints.py:1099-1132` (`GET /api/v1/health/diagnostics`)
- **Root Cause:** `OPENAI_API_BASE` and `OLLAMA_API_BASE` accept arbitrary URLs without scheme (`https` in prod), hostname allowlisting, or private/link-local/loopback IP blocking (`169.254.169.254`, `127.0.0.0/8`, RFC1918). `GET /health/diagnostics` triggers outbound `httpx` requests to both URLs, uses `follow_redirects` defaults safely (default `False` in httpx, though not explicitly enforced) and returns raw `database` exception strings (`f"error: {str(e)}"` at line 1111) and `environment` to any authenticated user. In addition, `render.yaml:18-19` sets `OLLAMA_API_BASE=http://localhost:11434` in production.
- **Exploitability:** Misconfigured or attacker-influenced base URLs (and future Settings wiring for `slackWebhook` / `supabaseUrl` / custom LLM endpoints) enable Server-Side Request Forgery against cloud metadata services (`169.254.169.254`) or internal services. Any registered user calling `/health/diagnostics` can probe internal reachability and read raw DB error messages.
- **Recommended Remediation:**
  1. Implement a shared `validate_outbound_url()` utility (resolving DNS, enforcing `https://` in production, blocking loopback, link-local `169.254.0.0/16`, RFC1918 private networks, and IPv6 ULA/link-local, and disabling HTTP redirects on `httpx.AsyncClient(follow_redirects=False)`).
  2. Enforce `validate_outbound_url()` in `Settings` for `OPENAI_API_BASE` / `OLLAMA_API_BASE` (with an explicit opt-in flag only for local dev Ollama) and before any future user-configured webhook/provider requests.
  3. Restrict `/api/v1/health/diagnostics` to `admin` role and sanitize error messages (never return raw `str(e)`).
- **Required Tests:**
  - Unit tests blocking `http://169.254.169.254`, `http://127.0.0.1`, `http://10.0.0.1`, `file://`, and `http://` in production.
  - Authz test verifying non-admin users receive `403` on `/health/diagnostics` and errors do not expose raw exception strings.
- **Verification Status:** Verified Present (Confirmed in `config.py`, `openai.py`, `ollama.py`, `endpoints.py:1099-1132`).

---

### F-07: Production Config Validation Gaps & Permissive CORS Defaults
- **Severity:** High
- **Exact File and Location:**
  - `C:\LLMProject\backend\app\core\config.py:26-73`
  - `C:\LLMProject\backend\app\main.py:46-61, 69-84`
  - `C:\LLMProject\backend\seed.py:65-70`
- **Root Cause:**
  1. `Settings.validate_production_security()` does not reject default `DATABASE_URL` (`localhost`, `postgres:postgres`), insecure `ssl=disable` in `DATABASE_URL`, `OPENAI_API_KEY == "mock-openai-key"`, or `http://localhost:*` / `*` in `CORS_ORIGINS` when `ENVIRONMENT == "production"`.
  2. Default `CORS_ORIGINS` (`config.py:26-31` and fallback in `main.py:48-53, 73-78`) permanently includes `http://localhost:5173` and `http://localhost:3000`.
  3. `CORSMiddleware` configures `allow_methods=["*"]` and `allow_headers=["*"]` alongside `allow_credentials=True`.
  4. `backend/seed.py:68` hardcodes a real-looking password (`"Sakshi@2024"`) for a personal email address.
- **Exploitability:** Production deployments can inadvertently boot with localhost CORS origins (allowing local malicious pages to make credentialed cross-origin requests if visited by an authenticated user), mock OpenAI keys, or unencrypted/default database strings.
- **Recommended Remediation:**
  1. Extend `validate_production_security()` to forbid `localhost`/`127.0.0.1` and `*` in `CORS_ORIGINS`, forbid `ssl=disable` or `localhost` DB hosts in production, and warn/reject `mock-openai-key` if inference is enabled.
  2. Restrict `CORSMiddleware` `allow_methods` (`["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]`) and `allow_headers` (`["Authorization", "Content-Type", "X-Admin-Key", "X-API-Key", "X-Request-ID", "X-Correlation-ID"]`).
  3. Remove hardcoded personal email/password from `backend/seed.py` (use env vars or synthetic `demo@example.com` + random generated password).
- **Required Tests:**
  - Config unit tests verifying production rejects `CORS_ORIGINS="*"` or `http://localhost:5173` and rejects `DATABASE_URL` containing `ssl=disable` or `postgres:postgres@localhost`.
- **Verification Status:** Verified Present (Confirmed in `config.py`, `main.py`, `seed.py`).

---

### F-08: CSV Formula Injection, Unfiltered Export, & Raw Exception Leakage in Endpoints
- **Severity:** High
- **Exact File and Location:**
  - `C:\LLMProject\backend\app\api\v1\endpoints.py:1004-1096` (`export_traces`, `export_evaluations`)
  - `C:\LLMProject\backend\app\api\v1\endpoints.py:337-338, 575-576, 1663-1667`
- **Root Cause:**
  1. `export_traces` and `export_evaluations` write `t.trace_id`, `t.name`, `r.metric_name`, and `r.feedback` straight to `csv.writer` without neutralizing leading formula characters (`=`, `+`, `-`, `@`, `\t`, `\r`).
  2. `export_traces` ignores filter query params (even though `tracesService.exportTraces(params)` in `frontend/src/api/tracesService.js:45-50` passes filters) and returns raw `input_data`/`output_data` in JSON mode without pagination bounds beyond `limit=1000` or PII redaction.
  3. `ingest_trace`, `run_evaluation`, and `run_seed` return `str(e)` directly in HTTP responses (`400`/`500`), leaking SQLAlchemy/Pydantic internal details.
- **Exploitability:** Malicious trace names or LLM outputs exported to CSV execute spreadsheet formulas (DDE/command execution or data exfiltration) when opened in Excel/LibreOffice by an analyst. Raw error responses aid attackers in mapping schema and internal stack behavior.
- **Recommended Remediation:**
  1. Sanitize every CSV string cell with a neutralization helper (prefixing `' ` when `lstrip()` starts with `=`, `+`, `-`, `@`, `\t`, `\r`) and apply tenant filtering + requested filter params to `export_traces` and `export_evaluations`.
  2. Log detailed exceptions server-side with `request_id` and return generic error messages in HTTP 400/500 responses.
- **Required Tests:**
  - Export tests verifying cells starting with `=CMD(...)`, `+1`, `-1`, `@SUM(...)` are safely escaped in CSV output.
  - Error-handling tests verifying `ingest_trace` / `run_evaluation` / `run_seed` never expose internal exception text in HTTP responses.
- **Verification Status:** Verified Present (`endpoints.py:1025-1041, 1069-1096, 338, 576, 1667`).

---

### F-09: Frontend JWT Token Stored in `localStorage` (Duplicate Keys) & Weak Guest Mode Guard
- **Severity:** High
- **Exact File and Location:**
  - `C:\LLMProject\frontend\src\store\index.js:53-88` (`useAuthStore`)
  - `C:\LLMProject\frontend\src\api\client.js:15-31, 228-237, 302-337`
  - `C:\LLMProject\frontend\src\pages\Login.jsx:350-351, 666-675`
  - `C:\LLMProject\frontend\src\pages\Signup.jsx:392-393`
- **Root Cause:** Access tokens are stored in `localStorage` under two separate keys (`auth_token` and Zustand `persist` `auth-store`). During token refresh (`client.js:308-311`), `useAuthStore.getState().login(...)` updates both, while `logout` clears `auth_token` and `auth-store` asynchronously. Any XSS can read the JWT from `localStorage` and use it for 24 hours (`ACCESS_TOKEN_EXPIRE_HOURS = 24`). Additionally, `loginAsGuest()` writes `'guest-jwt-mock-token'` to `localStorage` and sets `isAuthenticated = true`, bypassing route guards client-side.
- **Exploitability:** Any XSS payload immediately compromises long-lived (24h) bearer JWTs from `localStorage` (unlike `HttpOnly` cookies). Guest mode mock adapter intercepts API calls client-side, which is fine for demo UI if clearly isolated, but requires strict server-side enforcement on every real endpoint.
- **Recommended Remediation:**
  1. Remove `token` persistence from `localStorage` (`auth_token` and `useAuthStore` `partialize`): keep short-lived (15m) access tokens **in memory only** (Zustand non-persisted state), and bootstrap authenticated sessions on page load via `POST /api/v1/auth/refresh` using the `HttpOnly` `refresh_token` cookie (or store access token in an `HttpOnly` cookie with CSRF protection).
  2. Ensure `guest` mode cannot send `'guest-jwt-mock-token'` to real backend endpoints (skip attaching `Authorization` header when `isGuest === true`).
- **Required Tests:**
  - Frontend tests confirming `localStorage` contains no JWT/access token after login or refresh, and session restore works via `/auth/refresh` cookie.
- **Verification Status:** Verified Present (`store/index.js:61-86`, `client.js:230`, `Login.jsx:351`, `Signup.jsx:393`).

---

### F-10: Password Hashing Uses `bcrypt` Instead of Argon2id & Missing Auth Rate Limits / Proxy IP Trust
- **Severity:** High
- **Exact File and Location:**
  - `C:\LLMProject\backend\app\core\password.py:1-14` (`bcrypt`)
  - `C:\LLMProject\backend\app\core\rate_limiter.py:9-94` (`RateLimiterMiddleware`)
  - `C:\LLMProject\backend\app\main.py:63`
- **Root Cause:**
  1. `password.py` uses `bcrypt` (which has a 72-byte password truncation boundary and was scheduled in Stage 1/2 report for Stage 3 migration to **Argon2id**).
  2. `RateLimiterMiddleware` uses an in-memory per-worker `dict` (reset on deploy/restart and not shared across workers), relies on raw `request.client.host` (behind Render/Nginx proxies, all users share the proxy IP unless trusted proxy headers are parsed), and applies only the generic `120 req/min` limit to `/api/v1/auth/login` and `/api/v1/auth/register` (no brute-force protection on login!).
- **Exploitability:** Attackers can run high-rate credential stuffing / password brute-force against `/api/v1/auth/login` (up to 120/min per IP, or distributed across proxies), or abuse `/api/v1/auth/register` for spam/account enumeration. Behind Render's reverse proxy, one rate-limited user can trigger 429s for all users if `client.host` resolves to the load balancer IP.
- **Recommended Remediation:**
  1. Migrate `hash_password` / `verify_password` to `argon2-cffi` (Argon2id) with transparent legacy `bcrypt` verification and automatic rehash-on-login.
  2. Add strict rate limits (e.g., 5–10/min per IP + per normalized email) on `/auth/login`, `/auth/register`, `/auth/refresh`, `/auth/forgot-password`, and `/auth/reset-password`, backed by Redis (or DB/sliding-window fallback) in multi-worker deployments.
  3. Configure trusted proxy header handling (`uvicorn --proxy-headers --forwarded-allow-ips=...` or Starlette trusted proxy IP extraction) so rate limiting uses the real client IP safely without spoofing.
- **Required Tests:**
  - Password tests verifying Argon2id hashes (`$argon2id$`) for new users and seamless login + rehash for legacy `$2b$` bcrypt hashes.
  - Rate-limiter tests verifying `/auth/login` throttles after configured threshold (`429`).
- **Verification Status:** Verified Present (`password.py:1-14`, `rate_limiter.py:23-51`).

---

### F-11: Alembic Online Migrations Bypass Strict Database TLS Configuration
- **Severity:** Medium
- **Exact File and Location:**
  - `C:\LLMProject\backend\alembic\env.py:41-51` (`run_migrations_online`)
  - `C:\LLMProject\backend\alembic.ini:3`
- **Root Cause:** `alembic/env.py` creates an engine via `async_engine_from_config(...)` using only `sqlalchemy.url` and `NullPool`, without invoking `get_engine_kwargs()` / `create_ssl_context()` from `app/db/session.py`.
- **Exploitability:** Running `alembic upgrade head` in production against a PostgreSQL/Supabase instance requiring TLS verification either fails to verify custom CA certificates (`SSL_CA_CERT`) or falls back to unverified/unencrypted negotiation depending on driver defaults.
- **Recommended Remediation:** Update `run_migrations_online()` in `backend/alembic/env.py` to build `connect_args` via `get_engine_kwargs(settings.DATABASE_URL, settings.ENVIRONMENT, settings.SSL_CA_CERT)` and pass them to `create_async_engine`.
- **Required Tests:** Unit test verifying `alembic/env.py` attaches the strict `ssl.SSLContext` when `ENVIRONMENT=production`.
- **Verification Status:** Verified Present (`alembic/env.py:41-51`).

---

### F-12: Weak CSP (`unsafe-inline` / `unsafe-eval` + Localhost) & Missing Frontend Security Headers
- **Severity:** Medium
- **Exact File and Location:**
  - `C:\LLMProject\backend\app\core\secure_headers.py:12-22`
  - `C:\LLMProject\frontend\vercel.json:1-11`
  - `C:\LLMProject\frontend\nginx.conf:1-15`
- **Root Cause:**
  1. `SecureHeadersMiddleware` sets `'unsafe-inline' 'unsafe-eval'` in `script-src` and hardcodes `http://localhost:8000 http://localhost:5173` in `connect-src` regardless of environment, and attaches CSP only to backend API responses rather than the HTML document served to browsers.
  2. `frontend/vercel.json` and `frontend/nginx.conf` do not configure `Content-Security-Policy`, `Strict-Transport-Security`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, or `Permissions-Policy`.
- **Exploitability:** Browsers loading the frontend SPA from Vercel or Nginx receive no CSP, clickjacking (`frame-ancestors`/`X-Frame-Options`), or MIME-sniffing protections, amplifying the impact of any DOM/React XSS vulnerability.
- **Recommended Remediation:**
  1. Add security headers (`X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Strict-Transport-Security`, and a strict CSP without `'unsafe-eval'`) to both `frontend/vercel.json` and `frontend/nginx.conf`.
  2. Tighten `SecureHeadersMiddleware` in `backend/app/core/secure_headers.py` to remove `'unsafe-eval'` / `'unsafe-inline'` from `script-src` and conditionally include localhost only when `ENVIRONMENT != "production"`.
- **Required Tests:** Header inspection tests on backend responses and static header assertions in CI for `vercel.json` / `nginx.conf`.
- **Verification Status:** Verified Present (`secure_headers.py:12-22`, `vercel.json`, `nginx.conf`).

---

### F-13: Frontend Unredacted Console Logging & Sensitive Data Caching in `localStorage`
- **Severity:** Medium
- **Exact File and Location:**
  - `C:\LLMProject\frontend\src\lib\logger.js:1-7`
  - `C:\LLMProject\frontend\src\hooks\useApi.js:12-45`
  - `C:\LLMProject\frontend\src\api\client.js:30, 262, 270, 323, 347`
  - `C:\LLMProject\frontend\src\pages\Signup.jsx:395`
  - `C:\LLMProject\frontend\src\pages\Settings.jsx:59`
  - `C:\LLMProject\frontend\src\pages\TraceExplorer.jsx:105`
  - `C:\LLMProject\frontend\src\pages\Alerts.jsx:28`
  - `C:\LLMProject\frontend\src\components\ErrorBoundary.jsx:14`
- **Root Cause:** `frontend/src/lib/logger.js` unconditionally forwards all debug/info/error payloads to `console.*` in production without redaction. `useApi.js` caches full API responses (which can include trace prompts/responses and evaluation data) in plaintext `localStorage` via `cacheKey`. Multiple pages log raw error objects (`err.original` includes Axios config and `Authorization` headers!) to `console.error`/`console.warn`.
- **Exploitability:** Axios error objects logged to the browser console contain `config.headers.Authorization` (Bearer JWT) and full response payloads, exposing tokens and telemetry to shared workstations, browser extensions, or session-recording tools. Cached API responses persist in `localStorage` after logout.
- **Recommended Remediation:**
  1. Gate `frontend/src/lib/logger.js` (`debug`/`info`) behind `import.meta.env.DEV` and strip sensitive keys (`Authorization`, `token`, `password`, `apiKey`, `secret`) before logging errors.
  2. Stop logging full Axios `error` objects; log only sanitized status/message.
  3. Clear all `costlense_cache_*` / `useApi` caches from `localStorage` on logout (or migrate to in-memory/React-Query cache).
- **Required Tests:** Unit tests for `logger.js` redaction and `logout()` verifying all cached keys are cleared.
- **Verification Status:** Verified Present (Confirmed via static scan and file reads).

---

### F-14: Trace Export & Telemetry Pipeline Gaps (`AITelemetryService` & Silent Failure / Missing Redaction)
- **Severity:** Medium
- **Exact File and Location:**
  - `C:\LLMProject\backend\app\services\telemetry_service.py:20-25`
  - `C:\LLMProject\backend\app\services\ai_telemetry.py:10-56`
  - `C:\LLMProject\backend\app\api\v1\endpoints.py:579-605` (`GET /evaluations` synthetic stub)
- **Root Cause:**
  1. `TelemetryService.record_trace` silently swallows exceptions from `AITelemetryService.export_trace` (`except Exception: pass`).
  2. `AITelemetryService.export_trace` reads keys (`model`, `latency_ms`, `cost_usd`, `run_id`) that do not exist on `TracePayload` (`trace_id`, `start_time`, `end_time`, `spans`), sends unredacted attributes, and calls `mlflow.start_run` without validating tracking URI TLS/SSRF.
  3. `GET /api/v1/evaluations` (`endpoints.py:579-605`) generates synthetic random numbers (`random.uniform`) instead of reading tenant-scoped `Evaluation` records.
- **Exploitability:** Silent export failures obscure observability blind spots; unredacted attribute forwarding leaks PII/prompts to external telemetry sinks if OTel/MLflow/Phoenix are installed.
- **Recommended Remediation:**
  1. Map `AITelemetryService.export_trace` cleanly from `TracePayload` fields, scrub/omit raw prompt/response PII unless explicitly permitted, validate external tracking URIs (HTTPS + SSRF check), and log structured warnings instead of `except Exception: pass`.
  2. Replace synthetic random generator in `GET /evaluations` or gate behind explicit demo mode.
- **Required Tests:** Unit tests for `AITelemetryService.export_trace` field mapping, PII scrubbing, and non-fatal logged failure handling.
- **Verification Status:** Verified Present (`telemetry_service.py:22-25`, `ai_telemetry.py:10-56`, `endpoints.py:579-605`).

---

### F-15: Deployment, Container Hardening & CI/CD Security Gaps
- **Severity:** Medium
- **Exact File and Location:**
  - `C:\LLMProject\render.yaml:1-25`
  - `C:\LLMProject\backend\Dockerfile:1-17`
  - `C:\LLMProject\docker-compose.yml:21-55`
  - `C:\LLMProject\.github\workflows\ci.yml:1-77`
- **Root Cause:**
  1. `render.yaml` omits `ADMIN_SECRET_KEY`, `CORS_ORIGINS`, and `SSL_CA_CERT`, sets `OLLAMA_API_BASE: http://localhost:11434` in cloud production, and runs `uvicorn app.main:app --host 0.0.0.0 --port $PORT` without `--proxy-headers` or migration step.
  2. `backend/Dockerfile` runs as `root` (`USER` not set) and leaves `build-essential` installed in the runtime layer.
  3. `.github/workflows/ci.yml` has no secret scanning (`gitleaks`), no dependency vulnerability scan (`pip-audit`, `npm audit`), and no Python SAST (`bandit`), even though `bandit` and `pip-audit` are present in the local `venv`.
  4. `frontend/Dockerfile` / `nginx.conf` serves over HTTP on port 5173 without security headers or non-root user configuration.
- **Exploitability:** Container compromise yields root inside the backend container; missing CI security gates allow secrets, vulnerable dependencies, or insecure code patterns to merge into `main`/`develop` undetected.
- **Recommended Remediation:**
  1. Update `backend/Dockerfile` to use a multi-stage build and run under a dedicated non-root user (`adduser --system appuser`).
  2. Update `render.yaml` to declare `CORS_ORIGINS`, `ADMIN_SECRET_KEY` (`sync: false`), `SSL_CA_CERT` (`sync: false`), remove localhost `OLLAMA_API_BASE` default in cloud production, and enable `--proxy-headers`.
  3. Add CI jobs in `.github/workflows/ci.yml` for `gitleaks`, `pip-audit`, `npm audit --audit-level=high`, and `bandit -r backend/app`.
- **Required Tests:** Docker build/non-root user verification (`id` check) and green CI workflow execution on PR.
- **Verification Status:** Verified Present (`render.yaml`, `backend/Dockerfile`, `ci.yml`).

---

## 3. PRIORITIZED IMPLEMENTATION PLAN (CONTROLLED PHASES)

Each phase below is independently verifiable and preserves existing working features.

### Phase 0 — Hygiene, Gitleaks Verification & Commit Boundary (Pre-Code)
- **Actions:** Install `gitleaks` in environment/CI and run full working-tree + history scan; commit reviewed Stage 1/2 + staged `frontend/.env.production` removal cleanly (separating unfinished auth/telemetry edits if needed); confirm manual rotation of Supabase DB password, Resend/SendGrid key, OpenAI key, `JWT_SECRET_KEY`, and `ADMIN_SECRET_KEY` in Render/Vercel; only rewrite Git history with `git filter-repo` after explicit approval.
- **Verification Gate:** `gitleaks detect --no-git` returns 0 findings; production env vars verified in Render/Vercel/Supabase.

### Phase 1 — Authentication, Token Lifecycle & OTP Hardening (Addresses F-03, F-05, F-10)
- **Actions:**
  1. Exempt `/auth/refresh` and `/auth/logout` from `get_current_user`; enforce `"type": "access"` on access tokens (15–30m TTL) and `"type": "refresh"` on refresh tokens.
  2. Hash refresh tokens (SHA-256) in `refresh_tokens`; add reuse detection revoking user token family on replay; set `Secure` cookie flag via environment/proxy headers.
  3. Migrate `password.py` to Argon2id (`argon2-cffi`) with transparent bcrypt verification + rehash on login.
  4. Replace `random.randint` OTP with `secrets`, hash OTPs in `password_reset_tokens` with max 5 attempts lockout, normalize timezone comparison, remove OTP from `email_service.py` logs & URLs, and resolve/remove fake OTP check in `Signup.jsx`.
  5. Add strict rate limiting to `/auth/login`, `/auth/register`, `/auth/refresh`, `/auth/forgot-password`, and `/auth/reset-password` with trusted proxy IP extraction.
- **Verification Gate:** New + existing `pytest` auth & security suite passing; Ruff + MyPy clean.

### Phase 2 — Ingestion Auth, Multi-Tenant Isolation & RBAC (Addresses F-01, F-02)
- **Actions:**
  1. Introduce `api_keys` model (hashed ingestion keys scoped to `user_id`/`tenant_id`) and enforce authentication on `POST /api/v1/traces` + update `TelemetryCollector`.
  2. Add `owner_id` / `tenant_id` (via Alembic migration) to `Trace`, `Alert`, `Evaluation`, and tenant-scope all queries in repositories, services, exports, and analytics endpoints.
  3. Add `role` (`member`/`admin`) to `User` and enforce admin authorization on `POST /pricing` and `/health/diagnostics`.
- **Verification Gate:** Cross-tenant IDOR isolation tests, unauthenticated ingestion rejection tests (`401`), and RBAC `403` tests passing.

### Phase 3 — SSRF, Export Sanitization, Config & TLS Hardening (Addresses F-06, F-07, F-08, F-11, F-14)
- **Actions:**
  1. Implement `validate_outbound_url()` (HTTPS in prod, DNS/private/loopback/metadata IP blocking, `follow_redirects=False`) for `OPENAI_API_BASE`, `OLLAMA_API_BASE`, and future webhook/provider URLs.
  2. Harden `Settings.validate_production_security()` (CORS, DB URL, mock keys), tighten `CORSMiddleware` methods/headers, and remove hardcoded personal seed credentials in `seed.py`.
  3. Add strict TLS context to `backend/alembic/env.py`.
  4. Neutralize CSV formula injection in `/traces/export` and `/evaluations/export`, apply filter + tenant scope to exports, sanitize HTTP 400/500 exception responses, and fix `AITelemetryService` attribute mapping & PII scrubbing.
- **Verification Gate:** SSRF unit tests, CSV injection tests, Alembic TLS tests, and production config tests passing.

### Phase 4 — Frontend Secret Storage, CSP & Logging Hardening (Addresses F-04, F-09, F-12, F-13)
- **Actions:**
  1. Remove `openaiKey`, `supabaseKey`, `sendgridKey`, `slackWebhook` from `localStorage` (`Settings.jsx`); implement encrypted server-side settings endpoints returning masked status.
  2. Move access token out of `localStorage` into memory-only Zustand state backed by `HttpOnly` refresh cookie bootstrap on app load; prevent guest token from being sent to backend.
  3. Redact/gate `frontend/src/lib/logger.js` and Axios error logging; clear `localStorage` API caches on logout.
  4. Add strict CSP and security headers to `frontend/vercel.json`, `frontend/nginx.conf`, and `backend/app/core/secure_headers.py`.
- **Verification Gate:** `npm run lint`, `npm run build`, and frontend verification confirming zero secrets/JWTs in `localStorage` and strict security headers on responses.

### Phase 5 — Container, Render & CI/CD DevSecOps Hardening (Addresses F-15)
- **Actions:**
  1. Harden `backend/Dockerfile` (multi-stage, non-root user) and `frontend/nginx.conf`.
  2. Update `render.yaml` (`CORS_ORIGINS`, `ADMIN_SECRET_KEY`, `SSL_CA_CERT`, `--proxy-headers`, remove localhost Ollama prod default).
  3. Add `gitleaks`, `pip-audit`, `npm audit`, and `bandit` gates to `.github/workflows/ci.yml`.
- **Verification Gate:** Full CI pipeline green, container non-root verification, and zero high/critical secret or dependency findings.
