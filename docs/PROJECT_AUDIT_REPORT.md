# COSTLENSE — COMPLETE PROJECT AUDIT & SECURITY ASSESSMENT REPORT

**Project:** CostLense (`llm-observability-pipeline`)  
**Workspace Path:** `C:\LLMProject`  
**Audit Date:** December 15, 2026  
**Branch:** `security-remediation` (HEAD: `e775e8a`)  
**Audit Scope:** Read-only architecture, functionality, security, testing, DevSecOps, and documentation assessment  

---

## 1. Executive Summary

CostLense is a full-stack LLM Observability and Cost-Performance Pipeline composed of a **FastAPI** asynchronous backend (`backend/`), a **React 18 + Vite** dashboard (`frontend/`), a **PostgreSQL / Supabase** persistence layer managed with **SQLAlchemy 2.0** and **Alembic**, and an untracked companion **HR Policy RAG Chatbot** sub-project (`hr-policy-chatbot/`).

### Key Conclusions

1. **Repository & Working-Tree State:** This is the original development workspace (`C:\LLMProject`), not a fresh clone. It contains 60 commits on branch `security-remediation`, local environment files and virtual environment artifacts, and **significant uncommitted work**: 22 modified tracked files, 1 staged deletion (`frontend/.env.production` — still present in `HEAD`), and untracked additions including Alembic migrations (`49ed6f2079b9`, `c0e8a1fb474f`), `secure_headers.py`, `refresh_token.py`, `ai_telemetry.py`, security tests, `docs/security/`, `scratch/`, and `hr-policy-chatbot/`.
2. **Core Platform Maturity:** The telemetry ingestion schema, async SQLAlchemy repositories, JWT login/registration, and core React dashboard views (Overview, Analytics, Trace Explorer, Model Comparison, Alerts) are implemented and functional for single-tenant demo usage. However, **several advertised capabilities are partial, mocked, or disconnected**:
   - **Groq and Gemini providers do not exist in the CostLense backend** (`backend/app/providers/` supports only `openai` and `ollama`); Groq and Gemini live only inside the untracked `hr-policy-chatbot/` sub-project.
   - **Cross-project telemetry integration is broken:** `hr-policy-chatbot/backend/app/core/telemetry.py` posts a flat payload (`run_id`, `model`, `latency_ms`, etc.) to `/api/v1/traces`, which is incompatible with CostLense's `TracePayload` schema (`trace_id`, `name`, `start_time`, `end_time`, `spans`) and silently fails.
   - **Mocked / Stubbed Features:** `GET /api/v1/evaluations` returns 210 randomly generated SQuAD v2.0 runs (`endpoints.py:579-605`); `GET /api/v1/analytics/kpis` returns hardcoded percentage deltas; `Settings.jsx` stores all settings and API keys in browser `localStorage` with no backend API; `Signup.jsx` performs a simulated `setTimeout` OTP check; and Mann-Whitney U statistical testing / Slack / daily SendGrid digest jobs are not implemented.
3. **Security Posture:** Although Stage 1 & Stage 2 remediations on the working tree fixed `.env.example` secret leaks, hardened `/admin/seed`, added production `JWT_SECRET_KEY` validation, and restored strict PostgreSQL TLS verification in `backend/app/db/session.py`, **multiple Critical and High security vulnerabilities remain**:
   - Unauthenticated `POST /api/v1/traces` telemetry ingestion (**SEC-01**, Critical).
   - Complete absence of multi-tenant isolation and RBAC across domain tables and endpoints (**SEC-02**, Critical).
   - Broken `/auth/refresh` and `/auth/logout` authentication exemptions, refresh tokens usable as access tokens, and plaintext refresh token storage (**SEC-03**, Critical).
   - Plaintext third-party API keys and Supabase service-role secrets stored in `localStorage` (**SEC-04**, Critical).
   - Unauthenticated file upload with path traversal in `hr-policy-chatbot` (**SEC-05**, Critical).
   - Weak `random.randint` OTPs, plaintext OTP storage/logging/URL exposure, missing brute-force lockouts, and fake client-side signup OTP (**SEC-06**, High).
   - SSRF risks on provider/webhook URLs and raw DB error leakage in `/health/diagnostics` (**SEC-07**, High).
   - CSV formula injection, raw exception leakage, permissive CORS defaults, `localStorage` JWT storage, unredacted console logging, `bcrypt` 72-byte limit / weak auth rate limiting, and 20 `npm audit` vulnerabilities (1 critical, 10 high).
   - Historical credentials remain across Git history (~14+ commits) and require provider key rotation and coordinated history rewrite.

### Overall Readiness Verdict

**Not production-ready** for multi-tenant or public enterprise deployment until Critical and High security findings (especially SEC-01 through SEC-11), broken refresh-token routing, and credential rotations are completed.

---

## 2. Project Identification & Git Verification

| Property | Verified Value |
| :--- | :--- |
| **Absolute Workspace Path** | `C:\LLMProject` |
| **Git Repository Root** | `C:/LLMProject` |
| **GitHub Remote (`origin`)** | `https://github.com/Sakshisrivastava01/llm-observability-pipeline.git` (fetch & push) |
| **Current Branch** | `security-remediation` |
| **Local Branches** | `develop`, `feature/platform-enhancements`, `main`, `security-remediation` |
| **Remote Branches** | `origin/HEAD -> origin/main`, `origin/develop`, `origin/feature/platform-enhancements`, `origin/main` |
| **Total Commits (`HEAD`)** | `60` |
| **Latest Commit** | `e775e8a` (`2026-08-01 17:46:22 +0530`) — `fix: resolve Axios custom adapter path combination to fix live data loading and health state` |
| **Recent Commit History** | `e775e8a` (Axios adapter path fix) -> `07918be` (CSS SVG url-encoding) -> `46846e3` (bypassed Postgres TLS check) -> `23dfb34` (admin seed 500 fix) -> `fa68f7b` (admin seed endpoint) -> `05f1d78` (baseURL/availableModels fix) -> `3878bb3` (Axios adapter fallback) -> `4ffe9a1` (resilience/caching) -> `15136a6` (DB SSL/CORS fallback) -> `5152664` (audit security/caching) |
| **Working-Tree Status** | **Dirty:** `22` modified tracked files (`577+` / `116-` lines in `git diff --stat`), `1` staged deletion (`D frontend/.env.production`), and `11` untracked files/directories (`49ed6f2079b9_add_refresh_tokens.py`, `c0e8a1fb474f_add_indexes.py`, `secure_headers.py`, `refresh_token.py`, `ai_telemetry.py`, `test_config_security.py`, `test_database_tls.py`, `test_security.py`, `docs/security/`, `hr-policy-chatbot/`, `scratch/`) |
| **Original Repo vs Fresh Clone** | **Original working repository:** `.git` created `2026-06-28`, local `venv/` created `2026-06-29`, local `.env` / `backend/.env` / `frontend/.env`, `.coverage`, `.ruff_cache`, `.mypy_cache`, `.pytest_cache`, `scratch/`, and uncommitted security-remediation edits are present on disk. |

---

## 3. Project Architecture & Component Communication

### 3.1 System Topology

```mermaid
flowchart TD
    User["User Browser (React 18 SPA)"] -->|HTTPS REST + Bearer JWT / Refresh Cookie| Vercel["Vercel Rewrite / Nginx / Vite Proxy (/api/v1)"]
    Vercel -->|Proxied JSON API| API["FastAPI Backend (backend/app/main.py)"]
    
    subgraph MiddlewarePipeline["FastAPI Middleware Stack"]
        SH["SecureHeadersMiddleware"] --> RL["RateLimiterMiddleware (In-Memory)"]
        RL --> CM["CorrelationMiddleware (Request/Correlation IDs)"]
        CM --> CORS["CORSMiddleware"]
    end

    API --> MiddlewarePipeline
    MiddlewarePipeline --> Auth["Auth Router (/api/v1/auth/*)"]
    MiddlewarePipeline --> CoreAPI["Domain Router (/api/v1/*)"]

    CoreAPI -->|AsyncSession + Strict TLS| PG[("PostgreSQL / Supabase")]
    Auth -->|Users, RefreshTokens, PasswordResetTokens| PG
    Auth -->|SMTP/HTTP API| SG["SendGrid API (Password Reset OTP)"]

    CoreAPI -->|Proxy Inference & LLM-as-Judge| PF["ProviderFactory"]
    PF -->|HTTPS REST| OAI["OpenAI API"]
    PF -->|HTTP REST| OLL["Ollama Local Server"]

    CoreAPI -->|TraceContext / SpanContext| SDK["In-App SDK (TelemetryCollector)"]
    SDK -->|HTTP POST /api/v1/traces| CoreAPI
    CoreAPI -.->|Optional Best-Effort Export| ExtObs["OTel / MLflow / Arize Phoenix"]

    HRBot["hr-policy-chatbot (Untracked Sub-project)"] -->|Groq / Gemini / OpenAI APIs| ExtLLMs["Groq, Gemini, OpenAI"]
    HRBot -->|ChromaDB Local| Chroma[("chroma_db/chroma.sqlite3")]
    HRBot -.->|"Broken Schema POST /api/v1/traces (422)"| CoreAPI
```

### 3.2 Communication Flows

1. **Frontend <-> Backend (`frontend/src/api/client.js`):**
   - React views fetch data via `useApi` (`frontend/src/hooks/useApi.js`) and service modules (`analyticsService.js`, `tracesService.js`, `services.js`) backed by a shared Axios instance (`apiClient`).
   - `apiClient` resolves `baseURL` from `VITE_API_URL || VITE_API_BASE_URL || '/api/v1'`, attaches `withCredentials: true`, injects `Authorization: Bearer <token>` from `useAuthStore` or `localStorage.getItem('auth_token')`, and routes through a custom Axios `adapter` that intercepts requests in **Guest Mode** (`isGuest === true`) to return synthetic JSON objects locally without hitting the backend.
   - On `502`/`503`/`504` or network errors, `apiClient` retries up to 3 times with exponential backoff (`2s`, `4s`, `8s`) to handle Render cold starts. On `401`, it attempts silent renewal via `POST /auth/refresh` (which currently fails in production due to missing router exemption — see **SEC-03**).
   - In production on Vercel (`frontend/vercel.json`), relative `/api/v1/:path*` requests rewrite to `https://llm-observability-pipeline.onrender.com/api/v1/:path*`.

2. **Backend <-> Database (`backend/app/db/session.py` & `backend/app/repositories/`):**
   - FastAPI injects an `AsyncSession` via `get_db()`, which auto-commits on clean exit and rolls back on exceptions.
   - PostgreSQL connections in `production` or with `ssl=require` use `create_ssl_context()` (`ssl.CERT_REQUIRED`, `check_hostname=True`, optional `SSL_CA_CERT`).
   - Note: `backend/alembic/env.py` configures its own `async_engine_from_config` directly from `settings.DATABASE_URL` and bypasses `get_engine_kwargs()`.

3. **Backend <-> AI Providers (`backend/app/providers/` & `backend/app/evaluation/`):**
   - `ProviderFactory` (`backend/app/providers/__init__.py`) registers only `openai` (`OpenAIProvider`) and `ollama` (`OllamaProvider`).
   - `POST /api/v1/inference` (`endpoints.py:646-758`) invokes `ProviderFactory.get(req.provider)`, wraps execution in `TraceContext` and `SpanContext` (`contextvars`), and uses `CircuitBreakerRegistry` per provider.
   - Upon exiting `TraceContext`, `TelemetryCollector.submit_trace()` (`backend/app/sdk/collector.py`) performs an out-of-band HTTP `POST` to `TELEMETRY_INGEST_URL` (default `http://localhost:8000/api/v1/traces`) rather than writing directly to the active `AsyncSession`.
   - LLM-as-judge scorers (`HallucinationScorer`, `GroundednessScorer`, `FaithfulnessScorer`) hardcode `ProviderFactory.get("openai")` with model `"gpt-3.5-turbo"` (`backend/app/evaluation/base.py:36-40`).
   - **Groq & Gemini** integrations exist exclusively in `hr-policy-chatbot/backend/app/rag/` (`GroqGenerator`, `GeminiGenerator`, `GeminiEmbedder`), separate from the main CostLense backend.

4. **Backend <-> Telemetry & External Observability (`TelemetryService` & `AITelemetryService`):**
   - `POST /api/v1/traces` validates `TracePayload`, persists `Trace` and nested `Span` rows via `TraceRepository.create()`, evaluates static thresholds (latency > 5.0s or cost > \$0.05) to create `Alert` rows, and calls `AITelemetryService.export_trace()` inside a silent `try/except: pass`.

---

## 4. Technology Stack

| Layer | Technologies & Versions (from `requirements.txt`, `package.json`, configs) |
| :--- | :--- |
| **Frontend (CostLense)** | React `^18.3.1`, Vite `^5.3.5`, React Router DOM `^6.26.0`, Zustand `^4.5.4`, Axios `^1.7.2`, Recharts `^2.12.7`, Tailwind CSS `^3.4.7`, Framer Motion `^12.42.2`, Lucide React `^0.408.0`, `date-fns` `^3.6.0`, `clsx` `^2.1.1`, ESLint `^8.57.0` |
| **Backend (CostLense)** | Python `3.11` (CI/Docker) / `3.13.14` (local `venv`), FastAPI `>=0.110.0`, Uvicorn `>=0.28.0`, SQLAlchemy `>=2.0.28` (`asyncio`), `asyncpg >=0.29.0`, Pydantic `>=2.6.4`, `pydantic-settings >=2.2.1`, Alembic `>=1.13.1`, `httpx >=0.27.0`, `structlog >=24.1.0`, `pyjwt >=2.8.0`, `bcrypt >=4.1.0`, `sendgrid >=6.10.0`, `openai >=1.12.0`, `sentry-sdk[fastapi] >=2.0.0` |
| **Database** | PostgreSQL 16 (Docker/Supabase), SQLite (`aiosqlite >=0.20.0` for tests) |
| **Quality / Testing** | `pytest >=8.1.1`, `pytest-asyncio >=0.23.5`, `pytest-cov >=4.1.0`, `ruff >=0.3.2`, `mypy >=1.9.0`, `bandit`, `pip-audit` |
| **Deployment / CI** | Vercel (Frontend SPA + API rewrites), Render (Backend Web Service), Docker & Docker Compose (`postgres:16-alpine`, `python:3.11-slim`, `node:20-alpine`, `nginx:alpine`), GitHub Actions (`.github/workflows/ci.yml`) |
| **Sub-project (`hr-policy-chatbot/`)** | FastAPI `>=0.110.0`, ChromaDB `>=0.5.0`, `groq >=0.9.0`, `google-generativeai >=0.4.0`, `PyPDF2 >=3.0.1`, React 18 + Vite 5 |

---

## 5. Feature Implementation Status

| Feature / Module | Status | Evidence & Notes |
| :--- | :--- | :--- |
| **User Registration & Login (`POST /auth/register`, `/login`)** | **Implemented** | Validated via Pydantic (`schemas/auth.py`), bcrypt hashing, JWT access + `HttpOnly` refresh cookie (`routers/auth.py`). |
| **JWT Refresh & Logout (`POST /auth/refresh`, `/logout`)** | **Broken** | Routes are omitted from `exempt_paths` (`endpoints.py:1670-1686`), so expired access tokens are rejected with `401` by `get_current_user` before `refresh()` executes. |
| **Password Reset (`POST /auth/forgot-password`, `/reset-password`)** | **Partially Implemented** | Works end-to-end with SendGrid, but uses insecure `random.randint`, plaintext DB OTP, and logs OTPs (`email_service.py:12`). `ResetPassword.jsx` ignores `?token=` query params sent in the reset email link. |
| **Signup Email OTP Verification (`Signup.jsx:381-403`)** | **Mock / Placeholder** | Uses a client-side `1200ms` `setTimeout` accepting any 6 digits with no backend verification endpoint. Mobile phone field is collected in UI (`Signup.jsx:483`) and discarded. |
| **Trace Ingestion (`POST /api/v1/traces`)** | **Implemented (Insecure)** | Persists traces/spans and generates latency/cost alerts, but is unauthenticated and lacks tenant binding. |
| **Trace Explorer & Detail Drawer (`GET /traces`, `/traces/{id}`)** | **Implemented** | Server-side pagination, search, latency, model, and hallucination filters work (`endpoints.py:341-552`); detail drawer shows prompt, response, span timeline, and evaluations. |
| **CSV Exports (`GET /traces/export`, `/evaluations/export`)** | **Partially Implemented** | Streams CSV/JSON, but ignores query filter parameters sent by frontend (`tracesService.js:45`) and lacks CSV formula neutralization. |
| **Overview & Analytics Charts (`/analytics/kpis`, `/trends`, `/model-comparison`, `/latency-distribution`, `/advanced`)** | **Partially Implemented** | Aggregates real DB data, **but** `/analytics/kpis` returns hardcoded `change_pct` values (`8.4`, `-4.2`, `14.7`, `-0.8`) and ignores date/model filters; `/trends`, `/model-comparison`, `/latency-distribution`, and `/advanced` ignore `start_date`/`end_date` (or all filters). |
| **Regression Alerts (`GET /alerts`, `PATCH /alerts/{id}/resolve`, `POST /alerts/{id}/acknowledge`)** | **Partially Implemented** | Persists static threshold alerts (latency > 5.0s, cost > \$0.05) and supports resolve/acknowledge. **However**, `p_value` is hardcoded to `0.0123` (`endpoints.py:822`), `model` is guessed from description text, and the advertised **Mann-Whitney U 15-minute statistical test** does not exist. |
| **Evaluation History (`GET /api/v1/evaluations`)** | **Mock / Placeholder** | Generates 210 synthetic SQuAD v2.0 rows with `random.uniform` on every request (`endpoints.py:579-605`). |
| **Evaluation Scorers (`POST /api/v1/evaluations/run`)** | **Partially Implemented** | Similarity scorer (word-overlap Jaccard, not embedding cosine similarity) and LLM-as-judge prompts exist, but there is a **scale mismatch** (`hallucination.txt` scores `0.0–1.0` higher=better; UI/seed use `0–5` lower=better and label judge `"Ollama/Mistral"` while backend hardcodes OpenAI `gpt-3.5-turbo`). |
| **Inference Proxy (`POST /api/v1/inference`)** | **Partially Implemented / Fragile** | Supports `openai` and `ollama` only (no Groq/Gemini). Relies on `TelemetryCollector` posting back to `localhost:8000` before `Evaluation` FK inserts run, causing FK failures or silent evaluation drops (`except Exception: pass`). |
| **Model Pricing (`GET/POST /api/v1/pricing`)** | **Implemented (No UI / No RBAC)** | Backend CRUD exists, but no frontend UI manages pricing, and any user can overwrite global pricing. |
| **Settings Page (`frontend/src/pages/Settings.jsx`)** | **Placeholder (`localStorage` only)** | All API keys, Slack webhooks, SendGrid digests, detection thresholds, and Prometheus port `8001` toggles save solely to browser `localStorage` with zero backend APIs or workers. |
| **Guest Mode (`client.js:14-225`)** | **Implemented (Mock Adapter)** | Intercepts Axios requests client-side when `isGuest` is true. Note shape mismatch on `/evaluations` (`{ items: [...] }` in mock vs `[...]` in backend). |
| **HR Policy Chatbot (`hr-policy-chatbot/`)** | **Broken Integration** | RAG chatbot works locally with Groq/Gemini/Chroma, **but** frontend calls `/api/chat` instead of `/api/v1/chat`, and CostLense telemetry sends an incompatible JSON schema. |

---

## 6. Component-by-Component Assessment

### 6.1 Frontend Assessment (`frontend/`)

- **Routing & Guards (`frontend/src/App.jsx`):** Uses React Router v6 lazy-loaded routes with `RequireAuth` checking `useAuthStore().isAuthenticated`. Because `isAuthenticated` is persisted in `localStorage` (`auth-store`) and `loginAsGuest()` sets `isAuthenticated: true`, guards are purely client-side UX controls.
- **State Management (`frontend/src/store/index.js`):** Three Zustand stores (`useFilterStore`, `useAuthStore`, `useUIStore`). `useAuthStore` duplicates JWT storage in both `localStorage['auth_token']` and `localStorage['auth-store']`.
- **API Client (`frontend/src/api/client.js`):**
  - Custom `adapter` manually combines `baseURL` + `url` and invokes `axios({ ...configWithoutAdapter, url: fullURL, baseURL: '' })`.
  - Contains dead/unmatched service calls in `services.js`: `alertsService.getAlert(id)` (`GET /alerts/:id`) and `modelsService.getModelMetrics(model)` (`GET /models/:model/metrics`) have **no matching backend routes**.
  - On `401`, concurrent requests subscribe via `refreshSubscribers`, but if `/auth/refresh` fails, pending subscriber promises are never rejected (hanging callers until navigation reloads the page).
- **UI/UX & Functional Bugs:**
  - `Signup.jsx:272-279` password strength meter omits special characters (`[@$!%*?&]`), causing backend `422` rejections on passwords marked `"Strong"` in the UI.
  - `DataTable.jsx:46-55` sorts only the currently loaded page (`25` rows) client-side rather than full server-side datasets.
  - Vite build emits a chunking warning because `client.js` is both statically imported across services and dynamically imported inside `store/index.js:76`.

### 6.2 Backend Assessment (`backend/`)

- **Architecture & Layering:** Clean separation into `routers/` (`auth.py`), `api/v1/endpoints.py`, `services/`, `repositories/`, `models/` + `db/models/`, `providers/`, `evaluation/`, and `sdk/`. However, `endpoints.py` is monolithic (1,686 lines) and mixes inline SQL queries, business logic, mock data generation, and dead Pydantic classes (`LoginRequest`, `UserResponse`, `LoginResponse` at lines 208–221).
- **Runtime Reliability & Resource Leaks:**
  - `BaseProvider.__init__` (`providers/base.py:19`) instantiates a new `httpx.AsyncClient()` when `client=None` without closing it, leaking connection pools on `/api/v1/inference` and LLM evaluations, while `app.state.http_client` (`main.py:24`) goes unused.
  - `RateLimiterMiddleware` (`rate_limiter.py:14`) and `CircuitBreakerRegistry` (`circuit_breaker.py:49`) store state strictly in process memory, breaking consistency across multiple workers/instances and resetting on restarts.
  - `endpoints.py` swallows exceptions via `except Exception: pass` in `execute_inference` (lines 707, 726, 745) and `telemetry_service.py:24-25`.
  - `TelemetrySDK` (`sdk/base.py:7`) sets `ContextVar("active_spans", default=[])` using a mutable list default, though `TraceContext.__aenter__` clears it and `add_active_span` copies it.
  - `AnalyticsService` and `endpoints.py` execute full scans up to `limit(10000)` in Python memory for trends, model comparisons, percentiles, and worst responses instead of SQL aggregations.
- **Unused / Duplicate Code:**
  - `backend/app/models/pricing.py:23-24` (`class Pricing: pass`), `backend/app/models/base.py:11-16` (`TimestampMixin`), `endpoints.py:208-221` (unused auth schemas), `SpanRepository` (`repositories/span_repository.py` — never imported anywhere), and `alembic/versions/49ed6f2079b9` dropping 6 indexes (only 3 restored in `c0e8a1fb474f`).

### 6.3 Database Assessment (`backend/alembic/` & `backend/app/models/`)

- **Schema:** 8 tables across migrations: `trace`, `span`, `evaluation`, `model_pricing`, `alert`, `users`, `password_reset_tokens`, `refresh_tokens`.
- **Gaps:**
  - No `owner_id` / `tenant_id` foreign keys or PostgreSQL Row-Level Security (RLS) policies on telemetry/alert/evaluation/pricing tables.
  - `users` lacks `role` / `is_admin` columns.
  - `password_reset_tokens` lacks `failed_attempts` / lockout tracking and stores plaintext `otp`.
  - `refresh_tokens` stores raw JWT strings instead of SHA-256 hashes and lacks `token_family` / `replaced_by` tracking.
  - Migration `49ed6f2079b9` dropped `ix_alert_status`, `ix_alert_timestamp`, `ix_evaluation_timestamp`, and `ix_span_span_type`, which were not re-added in `c0e8a1fb474f`.
  - `alembic/env.py` does not reuse `get_engine_kwargs()` for production TLS verification.

### 6.4 API Assessment

- **Authentication Enforcement:** Global router loop (`endpoints.py:1670-1686`) protects most routes with `get_current_user`, **except**:
  - `POST /traces` is intentionally exempt and completely unauthenticated.
  - `/auth/refresh` and `/auth/logout` are missing from `exempt_paths`, breaking cookie-based refresh when the access token is missing or expired.
- **Contract Consistency:**
  - Frontend passes `start_date`, `end_date`, `model` to almost all analytics/evaluation/alert/export endpoints, but most backend handlers ignore `start_date`/`end_date` and export filters.
  - `services.js` references two unimplemented routes (`GET /alerts/:id`, `GET /models/:model/metrics`).
  - `GET /traces` and `GET /analytics/*` default missing LLM span models to `"gpt-4o"` (`endpoints.py:470, 1177, 1367`), misattributing non-LLM or Ollama traces.

### 6.5 Deployment, Docker & CI/CD Assessment

- **Render (`render.yaml`):** Configures `ENVIRONMENT=production`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/health`. **Gaps:** Does not declare `ADMIN_SECRET_KEY`, `CORS_ORIGINS`, `SSL_CA_CERT`, or `TELEMETRY_INGEST_URL`; sets `OLLAMA_API_BASE=http://localhost:11434` in cloud production; lacks `--proxy-headers` and pre-deploy `alembic upgrade head`.
- **Vercel (`frontend/vercel.json`):** Rewrites `/api/v1/:path*` to `https://llm-observability-pipeline.onrender.com/api/v1/:path*` and serves SPA fallback. **Gaps:** No security headers (`CSP`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `HSTS`). Also, if `VITE_API_BASE_URL` points directly to `onrender.com` instead of `/api/v1`, `SameSite=Lax` cookies will be blocked cross-site by browsers.
- **Docker (`docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`):**
  - `backend/Dockerfile` runs as `root`, retains `build-essential` in the final image, and lacks `HEALTHCHECK`.
  - `frontend/nginx.conf` runs as `root`, lacks security headers, and fails to proxy `/api/v1` to `http://api:8000/api/v1` (making `BACKEND_API_URL` in `docker-compose.yml:50` a no-op).
  - `hr-policy-chatbot/backend/Dockerfile` also runs as `root` with no `HEALTHCHECK`.
- **CI/CD (`.github/workflows/ci.yml`):** Runs `ruff check`, `ruff format --check`, `mypy --strict -p app`, `pytest tests -v`, `eslint`, and `vite build`. **Gaps:** Does not trigger on `security-remediation`, lacks `gitleaks`, `bandit`, `pip-audit`, `npm audit`, and frontend automated tests, and uses mutable action tags (`@v4`, `@v5`).

---

## 7. Security Findings Register

### SEC-01 — Unauthenticated Telemetry Ingestion Endpoint (`POST /api/v1/traces`)
- **Severity:** Critical
- **Affected File and Location:**
  - `backend/app/api/v1/endpoints.py:329-339` (`ingest_trace`)
  - `backend/app/api/v1/endpoints.py:1670-1686` (`exempt_paths`)
  - `backend/app/sdk/collector.py:18-28` (`TelemetryCollector.submit_trace`)
- **Technical Explanation:** The router-level authentication loop explicitly exempts `POST /traces` (`"/traces"` in `exempt_paths`), and `ingest_trace` performs no `X-API-Key`, HMAC, or Bearer JWT check. `TelemetryCollector.submit_trace` likewise sends unauthenticated `POST` requests with no credentials.
- **Potential Impact:** Any unauthenticated external actor can inject forged traces, manipulate token/cost metrics, trigger false latency/cost alerts, poison analytics, and exhaust database storage.
- **Recommended Remediation:** Implement scoped, hashed ingestion API keys (`api_keys` table storing SHA-256 hash, prefix, `user_id`/`tenant_id`, scopes, revocation state) or require `get_current_user` / `get_ingestion_principal` on `POST /api/v1/traces`; remove `"/traces"` from unauthenticated `exempt_paths`; enforce payload and span count bounds; update `TelemetryCollector` to send an API key header (and avoid self-HTTP calls inside `execute_inference`).
- **Dependencies and Testing Requirements:** Requires `api_keys` model + Alembic migration; add pytest tests verifying `401` for missing/invalid/revoked keys and `201` with tenant binding for valid keys.

---

### SEC-02 — Missing Multi-Tenant Data Isolation & Role-Based Access Control (IDOR / Privilege Escalation)
- **Severity:** Critical
- **Affected File and Location:**
  - `backend/app/models/trace.py:14-41`, `span.py:13-53`, `alert.py:9-23`, `evaluation.py:13-42`, `pricing.py:6-21`
  - `backend/app/db/models/user.py:9-28`
  - `backend/app/api/v1/endpoints.py:341-1571`
  - `backend/app/services/analytics_service.py:8-92`, `advanced_analytics_service.py:10-222`
- **Technical Explanation:** Domain tables lack `owner_id` / `tenant_id` foreign keys, and `User` has no `role` or `is_admin` attribute. Route handlers attach `Depends(get_current_user)` only at the router level without passing `current_user` into handlers or repository queries, so every query returns global records across all users. Public self-registration (`/auth/register`) is open.
- **Potential Impact:** Any newly registered user can read and export every other user's prompts, responses, costs, and evaluations (`GET /traces`, `/traces/{id}`, `/traces/export`, `/evaluations/export`), resolve/acknowledge other users' alerts, and overwrite global model pricing (`POST /pricing`) or probe infrastructure diagnostics (`GET /health/diagnostics`).
- **Recommended Remediation:** Add `owner_id`/`tenant_id` to `Trace`, `Alert`, `Evaluation`, and tenant-scoped pricing (or restrict global pricing writes to admins); add `role` (`member`/`admin`) to `User`; pass `current_user` into every route/service/repository query to enforce `owner_id == current_user.id` (or `tenant_id == current_user.tenant_id`); enforce `require_admin` on `POST /pricing` and `/health/diagnostics`.
- **Dependencies and Testing Requirements:** Requires Alembic schema migration + backfill strategy; add multi-user cross-tenant isolation tests (`user_a` vs `user_b` returning `404`/`403` and empty cross-tenant lists) and RBAC `403` tests.

---

### SEC-03 — Broken Auth Exemption on `/auth/refresh` & `/auth/logout`, Token Type Confusion, & Plaintext Refresh Tokens
- **Severity:** Critical
- **Affected File and Location:**
  - `backend/app/api/v1/endpoints.py:1670-1686` (`exempt_paths`)
  - `backend/app/core/security.py:15-60` (`verify_token`, `get_current_user`)
  - `backend/app/core/jwt.py:8-48` (`ACCESS_TOKEN_EXPIRE_HOURS`, `create_access_token`, `create_refresh_token`)
  - `backend/app/db/models/refresh_token.py:19-21` (`RefreshToken.token`)
  - `backend/app/routers/auth.py:77-202` (`login`, `refresh`, `logout`)
- **Technical Explanation:**
  1. `/auth/refresh` and `/auth/logout` are omitted from `exempt_paths`, forcing `get_current_user` (requiring a valid unexpired Bearer access token) on refresh and logout endpoints. `test_jwt_cookie_refresh_and_logout` (`test_security.py:53-82`) passed only because `conftest.py:70` injects a valid Bearer header into the test client.
  2. `create_access_token` omits a `"type": "access"` claim, and `get_current_user` never rejects `"type": "refresh"` tokens, enabling a 7-day refresh JWT to be used as an `Authorization: Bearer` access token.
  3. `RefreshToken.token` stores raw JWT strings in plaintext in PostgreSQL, and `refresh()` neither verifies the JWT signature/`type` claim nor revokes the user's token family upon replay of a revoked token.
  4. `ACCESS_TOKEN_EXPIRE_HOURS = 24` is excessive alongside refresh rotation, and `secure=request.url.scheme == "https"` (`auth.py:97, 170, 199`) evaluates to `False` behind TLS-terminating reverse proxies (Render) when `ProxyHeadersMiddleware` is absent. Also `samesite="lax"` blocks cross-origin cookie submission if the frontend calls Render directly instead of Vercel rewrites.
- **Potential Impact:** Silent session refresh fails in production once an access token expires; conversely, a stolen refresh token works as a 7-day Bearer access token, DB read exposure leaks active refresh tokens, and cookies may be transmitted without `Secure` behind proxies.
- **Recommended Remediation:** Add `/auth/refresh` and `/auth/logout` to `exempt_paths`; add `"type": "access"` and enforce `payload.get("type") == "access"` in `get_current_user` (reducing access TTL to 15–30 min); store SHA-256 hashes (`token_hash`) in `refresh_tokens`, verify JWT signature + `"type": "refresh"` in `/auth/refresh`, and revoke all user refresh tokens on replay of a revoked token; derive cookie `secure` from `settings.ENVIRONMENT == "production" or request.url.scheme == "https"` with trusted proxy header support and CSRF/Origin validation.
- **Dependencies and Testing Requirements:** Requires Alembic migration for `token_hash`; test unauthenticated `/auth/refresh` with valid cookie, rejection of refresh JWT as Bearer token (`401`), and replay detection revoking active tokens.

---

### SEC-04 — Plaintext Third-Party API Keys & Service Role Secrets in Browser `localStorage`
- **Severity:** Critical
- **Affected File and Location:**
  - `frontend/src/pages/Settings.jsx:53-93, 100-119`
- **Technical Explanation:** `Settings.jsx` persists `openaiKey`, `supabaseUrl`, `supabaseKey` (Supabase Service Key), `slackWebhook`, and `sendgridKey` in plaintext inside `localStorage['llm_center_settings']` while displaying `"Stored encrypted — never logged"` (`Settings.jsx:101`). No server-side settings API exists.
- **Potential Impact:** Any XSS vulnerability, malicious browser extension, or shared browser session can read `localStorage` and exfiltrate OpenAI, SendGrid, Slack, and Supabase service-role credentials (granting full database bypass).
- **Recommended Remediation:** Remove all secret persistence from `localStorage`; implement authenticated server-side settings endpoints (`GET/PUT /api/v1/settings`) encrypting secrets at rest (Fernet/KMS) and returning only masked indicators (e.g. `configured: true`, last 4 chars); update `Settings.jsx` to use write-only secret inputs and remove the false encryption label until server-side encryption is live.
- **Dependencies and Testing Requirements:** Requires new backend `user_settings` / `tenant_settings` encrypted table, migration, and tests asserting secrets are never returned in plaintext or written to `localStorage`.

---

### SEC-05 — Unauthenticated File Upload, Path Traversal, & Unsafe XML/Malware Stub in `hr-policy-chatbot`
- **Severity:** Critical
- **Affected File and Location:**
  - `hr-policy-chatbot/backend/app/api/v1/documents/documents.py:17-89` (`upload_document`, `list_documents`)
  - `hr-policy-chatbot/backend/app/api/v1/chat/chat.py:16-65` (`chat`)
  - `hr-policy-chatbot/backend/app/security/document_validator.py:17-28` (`scan_for_malware`)
- **Technical Explanation:**
  1. `documents.py:71-73` writes uploaded files to `os.path.join(DOCS_DIR, file.filename)` without `os.path.basename()` or resolved path containment checks, allowing `../` path traversal when `file.filename` ends in `.txt`/`.pdf`/`.docx`.
  2. Neither `/api/v1/documents/upload`, `/api/v1/documents`, nor `/api/v1/chat` enforces any authentication or authorization.
  3. `documents.py:53` parses `.docx` `word/document.xml` with stdlib `xml.etree.ElementTree.fromstring` rather than `defusedxml`.
  4. `document_validator.py:17-28` implements only a simulated EICAR string check while claiming antivirus scanning.
- **Potential Impact:** Unauthenticated attackers can overwrite arbitrary `.txt`/`.pdf`/`.docx` files on the server via path traversal, upload malicious/unscanned documents to poison RAG answers, and trigger unauthenticated LLM spend against Groq/Gemini/OpenAI keys.
- **Recommended Remediation:** Sanitize filenames (`os.path.basename` + UUID prefix + `Path.resolve().is_relative_to()` check), require authentication/admin authorization on upload and chat endpoints, use `defusedxml` for `.docx` parsing, verify actual PDF/ZIP magic bytes, and integrate real AV scanning or remove misleading AV claims.
- **Dependencies and Testing Requirements:** Add FastAPI tests for path traversal filenames (`../../evil.txt`), unauthenticated upload rejection (`401`/`403`), and malformed XML/ZIP rejection.

---

### SEC-06 — Weak OTP Generation, Plaintext Storage/Logging/URL Leakage, Missing Lockout, & Fake Signup Verification
- **Severity:** High
- **Affected File and Location:**
  - `backend/app/routers/auth.py:1, 216, 238-266`
  - `backend/app/db/models/password_reset.py:19`
  - `backend/app/repositories/auth_repository.py:26-39`
  - `backend/app/services/email_service.py:9-18`
  - `frontend/src/pages/Signup.jsx:381-403`
- **Technical Explanation:**
  1. `auth.py:216` generates 6-digit OTPs with non-cryptographic `random.randint(100000, 999999)` (flagged by Bandit `B311`).
  2. `PasswordResetToken.otp` stores OTPs in plaintext without `failed_attempts` or attempt lockout.
  3. `auth.py:248` compares `token.expires_at < now` without normalizing timezone-naive datetimes (unlike `refresh()`).
  4. `email_service.py:12` logs `otp=otp` in warning logs when `SENDGRID_API_KEY` is unset, and `email_service.py:17` appends `?token={otp}` to the reset link URL.
  5. `Signup.jsx:381-403` fakes email OTP verification with a `setTimeout` and logs the user in regardless of what 6 digits are entered.
- **Potential Impact:** Plaintext OTPs in logs/DB/URLs expose password reset tokens to log readers, browser history, and `Referer` headers; lack of per-token attempt lockout allows distributed brute-force of 6-digit OTPs; naive/aware datetime comparison can raise `TypeError` (500) on SQLite/naive timestamps; signup offers no real email ownership proof.
- **Recommended Remediation:** Use `secrets.randbelow(900000) + 100000`; store HMAC-SHA256 hash of OTPs and verify with `hmac.compare_digest`; add `failed_attempts` column (lock/invalidate after 5 failures); normalize `expires_at` UTC awareness; remove `otp=otp` from logs and `?token={otp}` from email URLs; back signup verification with a real server-side endpoint or remove the fake step.
- **Dependencies and Testing Requirements:** Requires Alembic migration on `password_reset_tokens`; add tests for hashed DB storage, 5-attempt lockout, and log capture asserting OTP absence.

---

### SEC-07 — SSRF via Unvalidated Outbound URLs & Raw Diagnostics Leakage
- **Severity:** High
- **Affected File and Location:**
  - `backend/app/core/config.py:14-15` (`OPENAI_API_BASE`, `OLLAMA_API_BASE`)
  - `backend/app/providers/openai.py:12, 37`, `ollama.py:12, 31`
  - `backend/app/api/v1/endpoints.py:1099-1132` (`GET /api/v1/health/diagnostics`)
  - `backend/app/services/ai_telemetry.py:35-39` (MLflow tracking URI)
  - `hr-policy-chatbot/backend/app/core/telemetry.py:24` (`costlense_api_url`)
- **Technical Explanation:** `OPENAI_API_BASE` and `OLLAMA_API_BASE` undergo no scheme (`https://` in prod), private/loopback/link-local IP (`169.254.169.254`, `127.0.0.0/8`, RFC1918), or DNS validation, and `httpx.AsyncClient` calls do not explicitly specify `follow_redirects=False`. `GET /health/diagnostics` probes both URLs and returns raw DB exception text (`f"error: {str(e)}"` at line 1111) and `environment` to any authenticated user. `render.yaml:18-19` also sets `OLLAMA_API_BASE=http://localhost:11434` in production.
- **Potential Impact:** Misconfigured or user/admin-controlled URLs (especially if `Settings.jsx` webhooks/URLs are wired later) allow SSRF against cloud metadata services (`169.254.169.254`) and internal hosts. Any registered user can trigger outbound probes and read raw DB error strings via `/health/diagnostics`.
- **Recommended Remediation:** Create a shared `validate_outbound_url()` helper (validating scheme, resolving DNS, blocking loopback/private/link-local/reserved IPs, setting `follow_redirects=False`); enforce it in `Settings` and outbound HTTP clients; restrict `/health/diagnostics` to `admin` role and sanitize error output.
- **Dependencies and Testing Requirements:** Unit tests blocking `169.254.169.254`, `127.0.0.1`, `10.0.0.1`, `file://`, and HTTP in production; RBAC `403` test for `/health/diagnostics`.

---

### SEC-08 — CSV Formula Injection, Unfiltered Exports, & Raw Exception Leakage
- **Severity:** High
- **Affected File and Location:**
  - `backend/app/api/v1/endpoints.py:1004-1096` (`export_traces`, `export_evaluations`)
  - `backend/app/api/v1/endpoints.py:337-338, 575-576, 1663-1667`
- **Technical Explanation:** `export_traces` and `export_evaluations` pass `t.trace_id`, `t.name`, `r.metric_name`, and `r.feedback` directly to `csv.writer` without neutralizing leading formula characters (`=`, `+`, `-`, `@`, `\t`, `\r`). Meanwhile `ingest_trace` (line 338), `run_evaluation` (line 576), and `run_seed` (line 1667) return `f"...: {str(e)}"` directly in HTTP error responses.
- **Potential Impact:** Opening exported CSVs in Excel/LibreOffice can execute injected formulas/commands; raw exception strings expose internal SQLAlchemy/Pydantic/database details.
- **Recommended Remediation:** Apply a CSV neutralization helper (prefixing `'` when `lstrip()` begins with `=`, `+`, `-`, `@`, `\t`, `\r`) to all exported string fields; log detailed errors server-side with `request_id` and return generic error messages to HTTP clients.
- **Dependencies and Testing Requirements:** Export unit tests verifying formula payloads are neutralized; API tests verifying internal exception details are not echoed in HTTP 400/500 responses.

---

### SEC-09 — Frontend JWT Storage in `localStorage` (Duplicate Keys) & Weak Guest Token Handling
- **Severity:** High
- **Affected File and Location:**
  - `frontend/src/store/index.js:53-88` (`useAuthStore`)
  - `frontend/src/api/client.js:228-237`
  - `frontend/src/pages/Login.jsx:350-351`, `Signup.jsx:392-393`
- **Technical Explanation:** Access JWTs (valid for 24h) are persisted in `localStorage` under both `auth_token` and Zustand `auth-store`. `loginAsGuest()` also writes `'guest-jwt-mock-token'` to `localStorage` and state, which the request interceptor attaches as `Authorization: Bearer guest-jwt-mock-token` for any unmocked endpoint.
- **Potential Impact:** Any XSS vulnerability immediately compromises 24-hour bearer tokens stored in `localStorage`.
- **Recommended Remediation:** Keep short-lived (15m) access tokens in memory only (remove `token` from `localStorage` and Zustand `persist`), bootstrap sessions on page load via `POST /auth/refresh` `HttpOnly` cookie, and skip attaching `Authorization` headers when `isGuest === true`.
- **Dependencies and Testing Requirements:** Depends on **SEC-03** fix; frontend tests verifying `localStorage` stores no JWTs after login/refresh.

---

### SEC-10 — `bcrypt` 72-Byte Limit, Weak Auth Brute-Force Rate Limiting, & Untrusted/Missing Proxy IP Handling
- **Severity:** High
- **Affected File and Location:**
  - `backend/app/core/password.py:1-14`
  - `backend/app/core/rate_limiter.py:9-94`
  - `backend/app/main.py:63`
- **Technical Explanation:** `password.py` uses `bcrypt` (72-byte password truncation, whereas Stage 1/2 docs planned Argon2id migration). `RateLimiterMiddleware` uses an in-memory per-worker dictionary, identifies clients via raw `request.client.host` (behind Render's proxy, all users share the load-balancer IP unless trusted proxy headers are parsed), and enforces only the global `120 req/min` limit on `/auth/login` and `/auth/register`.
- **Potential Impact:** Attackers can brute-force `/auth/login` at up to 120 req/min per IP (or unbounded across worker restarts/distributed IPs), while behind Render's proxy one abusive IP can trigger `429` for all users.
- **Recommended Remediation:** Migrate to Argon2id (`argon2-cffi`) with transparent legacy `bcrypt` verify + rehash-on-login; add strict per-IP and per-email rate limits (5–10/min) on `/auth/login`, `/auth/register`, and `/auth/refresh` backed by Redis (or shared store) in multi-worker setups; configure `--proxy-headers` with trusted proxy IPs.
- **Dependencies and Testing Requirements:** Tests verifying `$argon2id$` hashing, legacy `$2b$` rehash on login, and `429` throttling on `/auth/login`.

---

### SEC-11 — Permissive CORS Defaults, Incomplete Production Config Validation, & Hardcoded Seed Credentials
- **Severity:** High
- **Affected File and Location:**
  - `backend/app/core/config.py:26-73`
  - `backend/app/main.py:46-61, 69-84`
  - `backend/app/core/rate_limiter.py:67-83`
  - `backend/seed.py:65-70`
  - `hr-policy-chatbot/backend/app/main.py:17-25`
- **Technical Explanation:**
  1. `Settings.CORS_ORIGINS` and fallback lists in `main.py` and `rate_limiter.py` include `http://localhost:5173` and `http://localhost:3000` by default, even in production. `CORSMiddleware` sets `allow_methods=["*"]` and `allow_headers=["*"]` with `allow_credentials=True` (same in `hr-policy-chatbot`).
  2. `validate_production_security()` does not reject `localhost` / `*` in `CORS_ORIGINS`, default `postgres:postgres@localhost` or `ssl=disable` in `DATABASE_URL`, or `mock-openai-key` in production.
  3. `backend/seed.py:66-68` hardcodes a real-looking personal email and password (`"Sakshi@2024"`).
  4. Stage 1/2 security reports confirm historical credentials remain in Git history across ~14+ commits, and `frontend/.env.production` deletion is only staged (still in `HEAD`).
- **Potential Impact:** Localhost origins remain trusted for credentialed CORS in production; misconfigured production deployments can boot against mock keys or unencrypted DBs; `seed.py` and Git history expose credentials.
- **Recommended Remediation:** Reject `localhost`/`*` in `CORS_ORIGINS` and `ssl=disable`/default `DATABASE_URL` in production; restrict `allow_methods` and `allow_headers` explicitly; replace hardcoded credentials in `seed.py` with environment variables or synthetic placeholders; commit staged `.env.production` removal, rotate all historically exposed provider credentials, and rewrite Git history with `git-filter-repo`.
- **Dependencies and Testing Requirements:** Config unit tests for production `CORS_ORIGINS` and `DATABASE_URL` rejection; `gitleaks` scan returning 0 findings.

---

### SEC-12 — Frontend Dependency Vulnerabilities (`npm audit`: 1 Critical, 10 High, 9 Moderate)
- **Severity:** High
- **Affected File and Location:**
  - `frontend/package.json`, `frontend/package-lock.json`
- **Technical Explanation:** Running `npm audit` on `frontend/` reported **20 vulnerabilities**: 1 Critical (`cross-spawn` 7.0.0–7.1.0 command/argument injection on Windows), 10 High (`axios` `^1.7.2` with 12 advisories including prototype pollution, ReDoS, and `maxRedirects` bypass; `react-router`/`react-router-dom` `^6.26.0` open redirect via backslash/tab & ReDoS; `postcss`, `follow-redirects`, `brace-expansion`, `browserslist`, `js-yaml`, `nanoid`, `source-map-js`), and 9 Moderate (`esbuild`/`vite`, `glob`/`eslint`, `baseline-browser-mapping`, `postcss-selector-parser`).
- **Potential Impact:** Known vulnerable versions of `axios` and `react-router-dom` ship directly in the production frontend bundle (open redirects, ReDoS, prototype pollution); build-tool vulnerabilities (`cross-spawn`, `esbuild`) affect CI/developer machines.
- **Recommended Remediation:** Upgrade `axios`, `react-router-dom`, `vite`, and transitive dependencies via `npm audit fix` (and controlled major bump for `vite`/`eslint` where required), then re-verify `npm run lint`, `npm run build`, and `npm audit`.
- **Dependencies and Testing Requirements:** Re-run `npm audit`, `npm run lint`, `npm run build`, and route navigation smoke tests.

---

### SEC-13 — Missing PII Redaction in Telemetry Ingestion & External Export
- **Severity:** High
- **Affected File and Location:**
  - `backend/app/api/v1/endpoints.py:329-339` (`ingest_trace`)
  - `backend/app/sdk/context.py:48-59, 112-131`
  - `backend/app/services/telemetry_service.py:17-26`
  - `backend/app/services/ai_telemetry.py:10-56`
- **Technical Explanation:** CostLense stores and exports raw `input_data` (prompts) and `output_data` (responses) in PostgreSQL (`trace`, `span`) and exposes them in `GET /traces/{id}` and `GET /traces/export?format=json` with **zero PII detection or redaction**. Only `hr-policy-chatbot/backend/app/security/guardrails.py:25-32` masks basic emails/US phones/SSNs on chat input (and does not mask model outputs or API keys/tokens).
- **Potential Impact:** Sensitive user data, secrets, or regulated PII inside LLM prompts/completions are persisted indefinitely in plaintext JSON columns, exposed to any authenticated user (combined with SEC-02), and potentially forwarded to OTel/MLflow/Sentry.
- **Recommended Remediation:** Add a server-side PII/secret scrubbing pipeline (redacting emails, phones, SSNs, bearer tokens, `sk-`/`SG.`/`AIza`/`gsk_` key patterns) before storing or exporting telemetry payloads, configurable per tenant policy.
- **Dependencies and Testing Requirements:** Unit tests verifying PII and API-key patterns are redacted before DB persistence and external telemetry export.

---

### SEC-14 — Weak CSP (`unsafe-inline` / `unsafe-eval`), Missing Frontend Security Headers, & Backend-Frontend Header Split
- **Severity:** Medium
- **Affected File and Location:**
  - `backend/app/core/secure_headers.py:12-45`
  - `frontend/vercel.json:1-12`
  - `frontend/nginx.conf:1-15`
- **Technical Explanation:** `SecureHeadersMiddleware` sets `'unsafe-inline' 'unsafe-eval'` in `script-src` and hardcodes `http://localhost:8000 http://localhost:5173` in `connect-src` across all environments, and applies CSP only to backend JSON API responses rather than HTML documents. Meanwhile, `frontend/vercel.json` and `frontend/nginx.conf` configure **no** `Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Strict-Transport-Security`, or `Permissions-Policy`. (No `dangerouslySetInnerHTML`/`eval` sinks were found in `frontend/src`, which mitigates direct DOM XSS today.)
- **Potential Impact:** Frontend pages served from Vercel or Docker Nginx lack clickjacking, MIME-sniffing, and CSP protections, increasing the blast radius of any future XSS.
- **Recommended Remediation:** Add strict security headers to both `frontend/vercel.json` and `frontend/nginx.conf`; tighten `SecureHeadersMiddleware` to drop `'unsafe-eval'`/`'unsafe-inline'` from `script-src` and omit `localhost` origins in production.
- **Dependencies and Testing Requirements:** Automated header tests on backend responses and static assertions/smoke checks on Vercel/Nginx headers.

---

### SEC-15 — Unredacted Frontend Console Logging & Uncleaned `localStorage` Caches
- **Severity:** Medium
- **Affected File and Location:**
  - `frontend/src/lib/logger.js:1-7`
  - `frontend/src/api/client.js:30, 262, 270, 298, 323, 347`
  - `frontend/src/hooks/useApi.js:12-45`
  - `frontend/src/App.jsx:60, 73`
  - `frontend/src/pages/Signup.jsx:395`, `TraceExplorer.jsx:105`, `Alerts.jsx:28`, `Settings.jsx:59`, `ErrorBoundary.jsx:14`
- **Technical Explanation:** `logger.js` logs unconditionally in production without redaction. `client.js:298` attaches raw Axios `error` (containing `config.headers.Authorization` and response payloads) as `original`, which pages log to `console.error`. `useApi.js` and `App.jsx` persist API responses (`costlense_cache_*`) in `localStorage` and `logout()` never purges them.
- **Potential Impact:** Bearer tokens and cached trace/prompt payloads remain exposed in browser console logs and `localStorage` after sign-out.
- **Recommended Remediation:** Gate debug/info logging behind `import.meta.env.DEV`, redact `Authorization`/secret fields in `logger.js` and `client.js`, avoid attaching raw Axios config in normalized errors, and clear all `costlense_cache_*` keys in `logout()`.
- **Dependencies and Testing Requirements:** Unit tests for `logger.js` redaction and `logout()` storage cleanup.

---

### SEC-16 — Alembic Migrations Bypass Strict Database TLS Verification
- **Severity:** Medium
- **Affected File and Location:**
  - `backend/alembic/env.py:41-51` (`run_migrations_online`)
  - `backend/alembic.ini:3`
- **Technical Explanation:** While runtime `session.py` enforces `ssl.CERT_REQUIRED` and `check_hostname=True`, `alembic/env.py` creates its engine via `async_engine_from_config` without invoking `get_engine_kwargs()` / `create_ssl_context()`, omitting custom `SSL_CA_CERT` loading and strict verification during migrations.
- **Potential Impact:** Production migrations against TLS-enforced PostgreSQL/Supabase instances either fail certificate verification or fall back to driver defaults without strict hostname/CA enforcement.
- **Recommended Remediation:** Use `get_engine_kwargs(settings.DATABASE_URL, settings.ENVIRONMENT, settings.SSL_CA_CERT)` with `create_async_engine` inside `run_migrations_online()`.
- **Dependencies and Testing Requirements:** Unit test verifying `alembic/env.py` attaches `ssl.SSLContext` (`CERT_REQUIRED`, `check_hostname=True`) in production.

---

### SEC-17 — `AITelemetryService` Silent Failure, Schema Mismatch, & External URI Risks
- **Severity:** Medium
- **Affected File and Location:**
  - `backend/app/services/telemetry_service.py:22-25`
  - `backend/app/services/ai_telemetry.py:10-56`
- **Technical Explanation:** `TelemetryService.record_trace` silently swallows exceptions (`except Exception: pass`), and `AITelemetryService.export_trace` reads non-existent `TracePayload` keys (`model`, `latency_ms`, `cost_usd`, `run_id`) while invoking `mlflow.start_run` without tracking URI TLS/SSRF validation.
- **Potential Impact:** External telemetry exports fail silently or record empty/default metadata; unvalidated MLflow URIs risk SSRF/cleartext export.
- **Recommended Remediation:** Compute `model`, `latency_ms`, and `cost_usd` properly from `TracePayload` and its `spans`, validate external tracking URIs, scrub PII, and log structured warnings instead of `pass`.
- **Dependencies and Testing Requirements:** Unit tests mocking OTel/MLflow confirming field mapping and logged error handling.

---

### SEC-18 — Docker Container Hardening, Nginx Proxy Mismatch, & CI/CD Security Gates Missing
- **Severity:** Medium
- **Affected File and Location:**
  - `backend/Dockerfile:1-17`, `frontend/Dockerfile:1-24`, `frontend/nginx.conf:1-15`, `docker-compose.yml:1-57`
  - `hr-policy-chatbot/backend/Dockerfile:1-8`
  - `render.yaml:1-25`, `.github/workflows/ci.yml:1-77`
- **Technical Explanation:**
  1. All three Dockerfiles run containers as `root` with no `HEALTHCHECK`; `backend/Dockerfile` retains `build-essential` in runtime.
  2. `docker-compose.yml` exposes PostgreSQL port `5432` to the host with `postgres:postgres` credentials and passes `BACKEND_API_URL` to `dashboard`, which Nginx ignores (`nginx.conf` has no `/api/v1` proxy).
  3. `.github/workflows/ci.yml` excludes `security-remediation`, lacks `gitleaks`, `bandit`, `pip-audit`, and `npm audit` steps, and uses tag-pinned actions (`@v4`, `@v5`).
  4. `render.yaml` omits `ADMIN_SECRET_KEY`, `CORS_ORIGINS`, `SSL_CA_CERT`, and `--proxy-headers`, and sets `OLLAMA_API_BASE=http://localhost:11434`.
- **Potential Impact:** Container compromise yields `root`; Docker Compose dashboard cannot proxy API calls; vulnerable dependencies, secrets, or insecure code can merge without CI detection.
- **Recommended Remediation:** Convert Dockerfiles to multi-stage non-root builds with `HEALTHCHECK`; add `/api/v1` proxy to `nginx.conf`; update `render.yaml`; add `gitleaks`, `bandit`, `pip-audit`, and `npm audit` to `.github/workflows/ci.yml` and pin actions to commit SHAs.
- **Dependencies and Testing Requirements:** Container `id` non-root check, `docker compose` smoke test, and green CI security workflow.

---

### SEC-19 — Inconsistent CSRF / Cookie Policy Under Cross-Origin Production Deployments
- **Severity:** Low
- **Affected File and Location:**
  - `backend/app/routers/auth.py:93-100, 166-173, 196-201`
  - `frontend/vercel.json:2-5`
- **Technical Explanation:** `refresh_token` cookies are set with `samesite="lax"` and no explicit CSRF token or `Origin`/`Referer` verification on `/auth/refresh` and `/auth/logout`. While `SameSite=Lax` mitigates cross-site form POSTs, calling Render directly from Vercel (`VITE_API_BASE_URL=https://...onrender.com/api/v1`) treats the cookie as third-party cross-site, blocking cookie transmission in modern browsers unless routed through Vercel's same-origin `/api/v1` rewrite.
- **Potential Impact:** Refresh cookies silently fail in cross-origin configurations; switching to `SameSite=None` without `Origin` validation or double-submit CSRF tokens would expose `/auth/refresh` and `/auth/logout` to CSRF.
- **Recommended Remediation:** Standardize on same-origin proxying (`vercel.json` / `nginx.conf` `/api/v1` proxy) or pair `SameSite=None; Secure` with strict `Origin` header validation / CSRF token checks on cookie-authenticated endpoints.
- **Dependencies and Testing Requirements:** Integration test validating cookie acceptance from allowed `Origin` and rejection (`403`) on untrusted cross-site `Origin`.

---

## 8. Testing & Quality Assessment

All safe, non-destructive validation commands available in the local environment were executed directly against the current workspace (`C:\LLMProject`) without installing or upgrading any packages.

### 8.1 Executed Checks (Observed Results)

| Check | Exact Command Executed | Outcome | Details & Scope |
| :--- | :--- | :--- | :--- |
| **Backend Test Suite** | `$env:PYTHONPATH="C:\LLMProject\backend"; C:\LLMProject\venv\Scripts\python.exe -m pytest C:\LLMProject\backend\tests -v` | **PASSED (36/36)** | `13.18s`. Covers `test_auth.py` (9), `test_config_security.py` (9), `test_database_tls.py` (8), `test_enterprise.py` (3), `test_evaluation.py` (2), `test_inference.py` (1), `test_security.py` (3), `test_telemetry.py` (1). Uses in-memory SQLite (`aiosqlite`) and mocks OpenAI/SendGrid. **Limitation:** `conftest.py:70` injects a valid Bearer token on the `client` fixture, masking **SEC-03** (`/auth/refresh` & `/auth/logout` missing from `exempt_paths`). |
| **Ruff Linter** | `C:\LLMProject\venv\Scripts\ruff.exe check C:\LLMProject\backend` | **PASSED** | `0` errors (`All checks passed!`). |
| **Ruff Formatter** | `C:\LLMProject\venv\Scripts\ruff.exe format --check C:\LLMProject\backend` | **PASSED** | `80 files already formatted`. |
| **MyPy Strict Type Check** | `C:\LLMProject\venv\Scripts\python.exe -m mypy --config-file C:\LLMProject\pyproject.toml --explicit-package-bases C:\LLMProject\backend\app` | **PASSED** | `Success: no issues found in 62 source files` (`backend/tests` excluded per `pyproject.toml`). |
| **Bandit Python SAST** | `C:\LLMProject\venv\Scripts\python.exe -m bandit -r C:\LLMProject\backend\app` | **FINDINGS (Exit 1)** | Scanned `3,846` lines. `14` Low-severity findings (`B311` pseudo-random `random` usage including `auth.py:216` OTP generation, `endpoints.py` mock evals/seed; `B110` `try/except/pass` in `endpoints.py` and `telemetry_service.py`), `0` Medium/High. (Note: `bandit.exe` shim failed; module invocation succeeded.) |
| **Python Dependency Audit** | `C:\LLMProject\venv\Scripts\python.exe -m pip_audit -r C:\LLMProject\backend\requirements.txt` | **PASSED** | `No known vulnerabilities found` for `backend/requirements.txt` (note: requirements use unpinned `>=` ranges). |
| **Frontend ESLint** | `npm run lint` (in `C:\LLMProject\frontend`) | **PASSED** | `0` errors, `0` warnings. (Note: `.eslintrc.cjs` disables `no-unused-vars`, `react/prop-types`, `react-refresh/only-export-components`.) |
| **Frontend Vite Build** | `npm run build` (in `C:\LLMProject\frontend`) | **PASSED** | Built production bundle in `8.94s`. Emits chunking warning for `client.js` (mixed static/dynamic import) and `postcss.config.js` CJS/ESM reparse warning. |
| **Frontend Dependency Audit** | `npm audit` (in `C:\LLMProject\frontend`) | **FINDINGS (Exit 1)** | **20 vulnerabilities:** `1` Critical (`cross-spawn`), `10` High (`axios`, `react-router`/`react-router-dom`, `postcss`, `follow-redirects`, `brace-expansion`, `browserslist`, `js-yaml`, `nanoid`, `source-map-js`), `9` Moderate (`esbuild`/`vite`, `glob`/`eslint`, `baseline-browser-mapping`, `postcss-selector-parser`). |

### 8.2 Checks Not Executed or Missing

| Check | Status | Reason |
| :--- | :--- | :--- |
| **Frontend Unit / Component / E2E Tests** | **Missing (0 tests)** | No Vitest, Jest, React Testing Library, or Playwright/Cypress suite exists in `frontend/package.json`. |
| **`hr-policy-chatbot` Tests / Lint / Dependency Audit** | **Not Executed** | `hr-policy-chatbot/backend/tests/` contains only `__init__.py` (0 tests); `hr-policy-chatbot/frontend/package.json` has no `lint` or `test` script; dependencies (`chromadb`, `groq`, `google-generativeai`) are isolated from the main `venv`. |
| **PostgreSQL Live Integration & Alembic Migration Tests** | **Not Executed** | Pytest runs solely against SQLite `:memory:`; PostgreSQL-specific `JSON`, `UUID`, `Numeric`, `gen_random_uuid()`, and Alembic migrations were not tested against a live PostgreSQL instance in this audit. |
| **Gitleaks Secret Scan** | **Not Installed** | `gitleaks` binary is not installed in the local environment (historical leaks documented from `docs/security/` and git commit inspection). |
| **Docker Build / Runtime Container Tests** | **Not Executed** | Container builds (`docker compose build`) were not executed during this read-only audit. |

---

## 9. Documentation Assessment

| Document | Current State & Accuracy |
| :--- | :--- |
| `README.md` | **Outdated:** Mentions only OpenAI & Ollama (no mention of `hr-policy-chatbot`, refresh cookies, or password reset); `LICENSE` link points to an old local path `file:///c:/Users/saksh/OneDrive/Desktop/LLMProject/LICENSE` (line 216); lists `tests/` at root as automated test suite (actual tests moved to `backend/tests/`, root `tests/conftest.py` is empty). |
| `docs/api.md` | **Outdated & Inaccurate:** Shows mock login response (`"access_token": "mock-token-string"`), omits `/auth/register`, `/auth/refresh`, `/auth/forgot-password`, `/auth/reset-password`, `/inference`, `/pricing`, `/evaluations/run`, `/analytics/advanced`, `/analytics/latency-distribution`, `/health/diagnostics`, and `/admin/seed`. |
| `docs/architecture.md` | **Partially Accurate / Incomplete:** Documents `trace`/`span` schema and OpenAI/Ollama, but omits `users`, `refresh_tokens`, `password_reset_tokens`, `evaluation`, `alert`, `model_pricing`, auth flow, and `hr-policy-chatbot`. |
| `docs/deployment.md` | **Outdated:** Omits `JWT_SECRET_KEY`, `ADMIN_SECRET_KEY`, `SSL_CA_CERT`, `CORS_ORIGINS`, `SENDGRID_API_KEY`, and `VITE_API_URL`; references `llm-observability-pipeline.onrender.com` / `vercel.json` rewrites inconsistently. |
| `docs/screenshots/placeholders.txt` | **Incomplete:** Lists 6 planned screenshots (`overview_dashboard.png`, etc.), none of which exist in `docs/screenshots/`. |
| `frontend/README.md` | **Slightly Outdated:** References Railway URL example in Vercel instructions and omits signup/forgot-password/reset-password pages. |
| `docs/security/STAGE_1_AND_2_REMEDIATION_REPORT.md` & `FINAL_REMAINING_WORK_AUDIT.md` | **Accurate Security Logs:** Detailed security remediation tracking on `security-remediation` branch; however, `FINAL_REMAINING_WORK_AUDIT.md` predates the `hr-policy-chatbot` path-traversal/telemetry mismatch and `endpoints.py` functional audit findings documented here. |
| `.env.example` & `backend/.env.example` | **Inconsistent with local `.env`:** `backend/.env` contains `GROQ_API_KEY` and `GEMINI_API_KEY` which are absent from `backend/.env.example` (and unused by CostLense backend). |

---

## 10. Technical Debt & Missing Functionality

### 10.1 Technical Debt Summary
1. **Uncommitted Mixed Changes on `security-remediation`:** Stage 1/2 security fixes are mixed with partial Stage 3+ auth/telemetry changes and an untracked `hr-policy-chatbot/` sub-project.
2. **Dead / Unused Artifacts:** Root `tests/conftest.py` (0 bytes), `backend/app/models/pricing.py:23` (`class Pricing`), `backend/app/models/base.py` (`TimestampMixin`), `backend/app/repositories/span_repository.py`, `backend/app/api/v1/endpoints.py:208-221` (unused schemas), and `backend/.coverage` / `scratch/`.
3. **Broken `.exe` Shims in `venv/Scripts/`:** `bandit.exe` and `pip-audit.exe` fail silently because the virtualenv was likely relocated from an older path (`python -m <pkg>` still works).
4. **In-Memory Analytics Processing:** Multiple endpoints pull up to 10,000 traces with eager-loaded spans/evaluations into Python memory rather than executing SQL `GROUP BY` / percentile aggregations.
5. **Unpinned Python Dependencies:** `backend/requirements.txt` uses `>=` without upper bounds or lockfile hashes, creating non-reproducible builds.
6. **Dropped Migration Indexes:** `49ed6f2079b9` dropped 4 indexes (`ix_alert_status`, `ix_alert_timestamp`, `ix_evaluation_timestamp`, `ix_span_span_type`) that were never recreated.

### 10.2 Missing Functionality (Advertised vs. Actual)
1. **Groq & Gemini Provider Connectors in CostLense Backend:** Only `openai` and `ollama` exist in `backend/app/providers/`.
2. **Real SQuAD Benchmark Runner (`GET /evaluations`):** Currently a `random.uniform` stub.
3. **Mann-Whitney U Regression Scheduler & Notification Channels:** No background 15-minute statistical test job, Slack webhook dispatcher, or SendGrid daily digest report exists; `p_value` is hardcoded (`0.0123`).
4. **Server-Side Settings Persistence & Encrypted Secrets:** `Settings.jsx` is `localStorage`-only.
5. **True Signup Email OTP Verification:** `Signup.jsx` simulates verification client-side.
6. **Prometheus `/metrics` Endpoint:** Toggle exists in `Settings.jsx`, no metrics exporter exists in backend.
7. **Date-Range & Model Filtering Consistency:** `/analytics/kpis`, `/analytics/advanced`, `/analytics/trends`, `/analytics/model-comparison`, `/analytics/latency-distribution`, `/alerts`, `/traces/export`, and `/evaluations/*` fail to apply `start_date`/`end_date` (or any filters).
8. **Frontend Automated Test Suite:** Zero unit or E2E tests.

---

## 11. Prioritized Implementation Roadmap

### Phase 0 — Git Hygiene, Secret Rotation, & CI Gate Baseline (Immediate / Pre-Feature)
- Commit the staged removal of `frontend/.env.production`, separate clean Stage 1/2 security commits from incomplete edits, and decide whether `hr-policy-chatbot/` belongs in this repo or its own repository (removing `scratch/` from root).
- Rotate all previously exposed Supabase DB, SendGrid/Resend, OpenAI, Groq, Gemini, JWT, and Admin credentials in live dashboards, then run `git-filter-repo` with team coordination and `gitleaks` verification.
- Add `gitleaks`, `bandit`, `pip-audit`, and `npm audit` to `.github/workflows/ci.yml` and trigger CI on `security-remediation`.

### Phase 1 — Critical Auth, Ingestion Auth, Multi-Tenancy, & RBAC (Security Blockers)
1. **Fix Auth Lifecycle (SEC-03, SEC-10, SEC-06):** Exempt `/auth/refresh` and `/auth/logout` from `get_current_user`; enforce `"type": "access"` (15–30m TTL) vs `"type": "refresh"`; hash refresh tokens (SHA-256) in PostgreSQL with replay revocation; migrate `password.py` to Argon2id with bcrypt rehash-on-login; switch OTPs to `secrets`, HMAC-hashed storage, 5-attempt lockout, clean email logs/URLs, and strict `/auth/login` rate limiting with trusted proxy IP extraction.
2. **Secure Telemetry Ingestion & Multi-Tenancy (SEC-01, SEC-02):** Add hashed scoped `api_keys` for `POST /api/v1/traces` and `TelemetryCollector`; add `owner_id`/`tenant_id` and `User.role` via Alembic migration; scope every query, analytics aggregation, alert action, and export to the authenticated tenant; gate `POST /pricing` and `/health/diagnostics` behind `admin` role.
3. **Fix `hr-policy-chatbot` Criticals (SEC-05) or Quarantine:** Add auth, filename canonicalization (`os.path.basename` + path containment), and `defusedxml` to `documents.py`, and fix its `/api/v1/chat` and CostLense `TracePayload` contract.

### Phase 2 — Secret Storage, SSRF, Exports, & Frontend Hardening
1. **Server-Side Encrypted Settings & Memory-Only JWTs (SEC-04, SEC-09, SEC-15):** Build encrypted `/api/v1/settings` backend endpoints; remove all secrets and JWTs from `localStorage` (bootstrapping sessions via `/auth/refresh` cookie); redact `logger.js` and clear caches on logout.
2. **SSRF, CSV Injection, PII Redaction, & Error Sanitization (SEC-07, SEC-08, SEC-13, SEC-16, SEC-17):** Add `validate_outbound_url()` across providers/diagnostics/telemetry; neutralize CSV formula characters and apply export filters; scrub PII/API keys before trace persistence/export; strip `str(e)` from HTTP responses; attach strict TLS `get_engine_kwargs()` to `backend/alembic/env.py`; fix `AITelemetryService` mapping and `httpx.AsyncClient` lifecycle reuse.
3. **Headers & Dependency Upgrades (SEC-12, SEC-14):** Upgrade vulnerable npm packages (`axios`, `react-router-dom`, `vite`, etc.), tighten `SecureHeadersMiddleware`, and add security headers to `vercel.json` and `nginx.conf`.

### Phase 3 — Functional Completion, Providers, & DevSecOps Maturity
1. **Complete Core Features:** Align evaluation scoring scale (`0–1` vs `0–5`) and judge provider config; add `GroqProvider` and `GeminiProvider` to `backend/app/providers/`; implement real SQL/filtered analytics KPIs (removing hardcoded deltas) and real statistical regression alerting; replace mocked `GET /evaluations` and `Signup.jsx` fake OTP; remove missing frontend routes (`GET /alerts/:id`, `/models/:model/metrics`) or implement them.
2. **Container, Deployment & Testing Hardening (SEC-18):** Convert Dockerfiles to multi-stage non-root builds with `HEALTHCHECK`; add `/api/v1` proxy in `nginx.conf`; update `render.yaml`; restore dropped DB indexes; pin Python dependencies; and add Vitest + Playwright frontend tests plus PostgreSQL CI integration tests.
