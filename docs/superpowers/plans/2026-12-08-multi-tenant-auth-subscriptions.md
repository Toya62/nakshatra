# Unified Multi-Tenant, Self-Hosted Auth & Subscription Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build one unified, 100% free self-hosted multi-tenant + authentication + subscription quota system across Nakshatra's FastAPI backend and Next.js frontend.

**Architecture:** `TenantRegistry` resolves `tenant_id` (default `"default"` when `MULTI_TENANT_REQUIRED=false`) from `X-Tenant-Id`, subdomain, or tenant API key. A single SQLite database (`data/nakshatra.db`) stores tenant-scoped users (`UNIQUE(tenant_id, email)`), Google OAuth links, subscription tiers (`free`/`pro`), and atomic daily AI usage counters (`f"{tenant_id}:user:{id}"` / `f"{tenant_id}:guest:{ip}"`). JWTs bind `(sub, tenant_id, tier)` so tokens cannot replay across tenants; `SessionMemoryStore`, `proactive.py`, and `RateLimitMiddleware` partition by `tenant_id`; Next.js propagates `X-Tenant-Id` + `Authorization: Bearer` and renders `AuthModal`, live usage meter, and `PricingModal`.

**Tech Stack:** Python 3.11 (`sqlite3`, `hashlib.scrypt`, `hmac`, `httpx`), FastAPI, Pydantic v2, Starlette middleware, pytest, Next.js 16, TypeScript, Lucide icons, `node:test`.

**Spec:** Combined from `docs/superpowers/plans/2026-12-08-multi-tenant.md` and `docs/superpowers/plans/2026-12-08-auth-subscriptions-free-tier.md` against `main` (`6e800cf`).

## Global Constraints

- Zero paid third-party SaaS dependencies: stdlib `sqlite3` + HMAC-SHA256 JWT + standard Google Cloud OAuth 2.0 (`GOOGLE_OAUTH_CLIENT_ID`) + optional Stripe Checkout webhooks (`STRIPE_SECRET_KEY`).
- Single-tenant backwards compatibility: when `MULTI_TENANT_REQUIRED` is unset or `false`, requests without tenant headers resolve to `tenant_id="default"`.
- Deterministic astrology stays unlimited & free: `/chart`, `/transits`, `/yogas`, `/muhurtha`, `/compatibility`, `/panchanga` never require login or consume AI quota.
- Tiered AI daily limits: guest `2/day` (`FREE_GUEST_AI_DAILY_LIMIT`), signed-in `free` `5/day` (`FREE_USER_AI_DAILY_LIMIT`), `pro` `100/day` (`PRO_USER_AI_DAILY_LIMIT`).
- Slug safety: `tenant_id` must match `^[a-z0-9][a-z0-9-]{0,47}$`; invalid slugs return HTTP `400`.
- Password & secret hygiene: `hashlib.scrypt` with 16-byte random salt; `password_hash`, `api_key_hashes`, and `jwt_secret` never returned or logged.
- No em-dashes in user-facing UI strings or error messages.

## Review Focus

- Cross-tenant JWT replay: a valid JWT issued for `tenant-a` presented with `X-Tenant-Id: tenant-b` must be rejected (`401`).
- Cross-tenant `session_id` collision: two tenants both sending `session_id="s1"` must never share chat memory, alerts, or remedy plans.
- Spoofed `X-Tenant-Id` on protected tenants: if a tenant configures `api_key_hashes`, missing/wrong `X-API-Key` returns `401`/`403`.
- Concurrent quota race: simultaneous `/rag/ask` requests at `remaining == 1` must serialize via SQLite `BEGIN IMMEDIATE` so only one succeeds.
- Per-tenant rate limit isolation: Tenant A hitting `rpm_limit` returns `429` only for Tenant A, leaving Tenant B unaffected even from the same proxy IP.

---

### Task 1: Tenant Registry & Slug Resolution

**Files:**
- Create: `nakshatra/tenancy.py`
- Test: `tests/test_tenancy.py`

**Interfaces:**
- Consumes: `os.environ` (`MULTI_TENANT_REQUIRED`, `TENANTS_FILE`, `TENANTS_JSON`, `TENANT_BASE_DOMAIN`)
- Produces:
  - `TenantConfig(BaseModel)`: `tenant_id: str`, `display_name: str = "Nakshatra"`, `rpm_limit: int = 60`, `daily_ai_limit: int = 200`, `ai_model: str | None = None`, `system_prompt_prefix: str = ""`, `api_key_hashes: list[str] = []`, `enabled: bool = True`
  - `TenantContext(BaseModel)`: `tenant_id: str`, `config: TenantConfig`, `authenticated: bool`
  - `TenantRegistry`: `.get(tenant_id)`, `.resolve_from_headers(host, x_tenant_id, x_api_key, authorization)`, `.from_env()`
  - `validate_tenant_id(tenant_id: str) -> str`
  - `default_tenant_registry: TenantRegistry`

- [ ] **Step 1: Write the failing test**

```python
import hashlib
import pytest
from fastapi import HTTPException
from nakshatra.tenancy import TenantConfig, TenantRegistry, validate_tenant_id

def test_validate_tenant_id_and_protected_key():
    assert validate_tenant_id("acme-astro") == "acme-astro"
    with pytest.raises(HTTPException) as bad:
        validate_tenant_id("../admin")
    assert bad.value.status_code == 400

    key_hash = hashlib.sha256(b"secret-123").hexdigest()
    reg = TenantRegistry(tenants={"acme": TenantConfig(tenant_id="acme", api_key_hashes=[key_hash])})
    with pytest.raises(HTTPException) as unauth:
        reg.resolve_from_headers(host=None, x_tenant_id="acme", x_api_key=None, authorization=None)
    assert unauth.value.status_code == 401
    ctx = reg.resolve_from_headers(host=None, x_tenant_id="acme", x_api_key="secret-123", authorization=None)
    assert ctx.tenant_id == "acme" and ctx.authenticated is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_tenancy.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'nakshatra.tenancy'`

- [ ] **Step 3: Implement `nakshatra/tenancy.py`**

Implement `validate_tenant_id`, `TenantConfig`, `TenantContext`, `TenantRegistry` (with `hmac.compare_digest` key check and fail-fast JSON parsing for `TENANTS_FILE`/`TENANTS_JSON`).

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_tenancy.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/tenancy.py tests/test_tenancy.py
git commit -m "feat(tenancy): add TenantRegistry and header/key resolution"
```

---

### Task 2: Tenant-Aware SQLite AuthStore & Atomic AI Quotas

**Files:**
- Create: `nakshatra/auth_store.py`
- Test: `tests/test_auth_store.py`

**Interfaces:**
- Consumes: `AUTH_DB_PATH` (`data/nakshatra.db`), `FREE_GUEST_AI_DAILY_LIMIT` (`2`), `FREE_USER_AI_DAILY_LIMIT` (`5`), `PRO_USER_AI_DAILY_LIMIT` (`100`)
- Produces:
  - `UserRecord(BaseModel)`: `id: str`, `tenant_id: str`, `email: str`, `name: str`, `tier: Literal["free", "pro"]`, `provider: Literal["password", "google"]`, `created_at: str`
  - `UsageStatus(BaseModel)`: `tier: Literal["guest", "free", "pro"]`, `used_today: int`, `daily_limit: int`, `remaining: int`
  - `AuthStore(db_path)`: `.create_user(email, password, name="", tenant_id="default")`, `.authenticate_password(email, password, tenant_id="default")`, `.upsert_google_user(email, name, google_sub, tenant_id="default")`, `.get_user(user_id, tenant_id="default")`, `.set_user_tier(user_id, tier, tenant_id="default", stripe_customer_id=None)`, `.consume_ai_quota(subject_key, tier)`, `.get_usage_status(subject_key, tier)`

- [ ] **Step 1: Write the failing test**

```python
import pytest
from nakshatra.auth_store import AuthStore

def test_tenant_scoped_users_and_atomic_quota(tmp_path):
    store = AuthStore(tmp_path / "test.db")
    ua = store.create_user("same@example.com", "pass-12345", name="A", tenant_id="tenant-a")
    ub = store.create_user("same@example.com", "pass-67890", name="B", tenant_id="tenant-b")
    assert ua.id != ub.id
    assert store.authenticate_password("same@example.com", "pass-12345", tenant_id="tenant-b") is None
    assert store.get_user(ua.id, tenant_id="tenant-b") is None

    for _ in range(5):
        ok, _ = store.consume_ai_quota(f"tenant-a:user:{ua.id}", "free")
        assert ok is True
    ok, status = store.consume_ai_quota(f"tenant-a:user:{ua.id}", "free")
    assert ok is False and status.remaining == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_auth_store.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `nakshatra/auth_store.py`**

Create SQLite schema with `UNIQUE(tenant_id, email)`, WAL mode, `hashlib.scrypt` password hashing, and `BEGIN IMMEDIATE` atomic quota increment.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_auth_store.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/auth_store.py tests/test_auth_store.py
git commit -m "feat(auth): add tenant-scoped SQLite AuthStore and atomic AI quotas"
```

---

### Task 3: Tenant-Bound JWT Session Tokens & Google OAuth Verification

**Files:**
- Create: `nakshatra/auth_tokens.py`
- Test: `tests/test_auth_tokens.py`

**Interfaces:**
- Consumes: `AUTH_JWT_SECRET`, `GOOGLE_OAUTH_CLIENT_ID`, `UserRecord` (`nakshatra/auth_store.py`)
- Produces:
  - `create_access_token(user: UserRecord, ttl_seconds: int = 604800) -> str` (embeds `sub`, `tenant_id`, `tier`, `exp`)
  - `decode_access_token(token: str, expected_tenant_id: str | None = None) -> dict[str, Any] | None` (rejects signature mismatch, expiry, or `tenant_id` mismatch)
  - `verify_google_id_token(id_token: str, client_id: str | None = None) -> dict[str, Any]`

- [ ] **Step 1: Write the failing test**

```python
from nakshatra.auth_store import UserRecord
from nakshatra.auth_tokens import create_access_token, decode_access_token

def test_jwt_rejects_cross_tenant_replay(monkeypatch):
    monkeypatch.setenv("AUTH_JWT_SECRET", "test-secret-key-32-chars-minimum!!")
    user = UserRecord(id="u1", tenant_id="tenant-a", email="a@b.com", name="A", tier="free", provider="password", created_at="2026-12-08T00:00:00Z")
    tok = create_access_token(user)
    assert decode_access_token(tok, expected_tenant_id="tenant-a")["sub"] == "u1"
    assert decode_access_token(tok, expected_tenant_id="tenant-b") is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_auth_tokens.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `nakshatra/auth_tokens.py`**

Implement stdlib HMAC-SHA256 JWT (`base64url` header.payload.sig) with `hmac.compare_digest` and `expected_tenant_id` validation, plus `verify_google_id_token` via `httpx` against `https://oauth2.googleapis.com/tokeninfo`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_auth_tokens.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/auth_tokens.py tests/test_auth_tokens.py
git commit -m "feat(auth): add tenant-bound JWT tokens and Google ID token verification"
```

---

### Task 4: Tenant-Scoped Session Memory, Proactive Alerts & Rate Limiting

**Files:**
- Modify: `nakshatra/ai/memory.py:44-136`
- Modify: `nakshatra/ai/proactive.py`
- Modify: `nakshatra/rate_limit.py:20-95`
- Test: `tests/test_tenancy_isolation.py`

**Interfaces:**
- Consumes: `default_tenant_registry` (`nakshatra/tenancy.py`)
- Produces:
  - `SessionMemoryStore.get_merged_history(..., tenant_id: str = "default")` & `.append_turn(..., tenant_id: str = "default")`
  - `acknowledge_alerts(..., tenant_id: str = "default")`, `save_remedy_plan(..., tenant_id: str = "default")`, `get_remedy_plan(..., tenant_id: str = "default")`
  - `RateLimitMiddleware`: keys sliding window by `f"{tenant_id}:{client_ip}"` and honors `tenant.config.rpm_limit`

- [ ] **Step 1: Write the failing test**

```python
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nakshatra.ai.memory import SessionMemoryStore
from nakshatra.ai.proactive import save_remedy_plan, get_remedy_plan
from nakshatra.rate_limit import RateLimitMiddleware
from nakshatra.tenancy import TenantConfig, TenantRegistry

def test_memory_remedy_and_rate_limit_isolated():
    store = SessionMemoryStore()
    store.append_turn("s1", "h1", "Q?", "A", tenant_id="a")
    assert store.get_merged_history("s1", "h1", tenant_id="b") == []

    save_remedy_plan("s1", "h1", {"items": ["mantra"]}, tenant_id="a")
    assert get_remedy_plan("s1", "h1", tenant_id="b") is None

    reg = TenantRegistry(tenants={"a": TenantConfig(tenant_id="a", rpm_limit=1), "b": TenantConfig(tenant_id="b", rpm_limit=2)})
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware, registry=reg)
    @app.get("/ping")
    def ping(): return {"ok": True}
    c = TestClient(app)
    assert c.get("/ping", headers={"X-Tenant-Id": "a"}).status_code == 200
    assert c.get("/ping", headers={"X-Tenant-Id": "a"}).status_code == 429
    assert c.get("/ping", headers={"X-Tenant-Id": "b"}).status_code == 200
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_tenancy_isolation.py -v`
Expected: FAIL with `TypeError`

- [ ] **Step 3: Update `nakshatra/ai/memory.py`, `nakshatra/ai/proactive.py`, and `nakshatra/rate_limit.py`**

Prefix internal keys with `tenant_id` (`"default"` by default for backwards compatibility) and update `RateLimitMiddleware` to resolve `tenant` from `registry`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_tenancy_isolation.py tests/test_ai_trust.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/ai/memory.py nakshatra/ai/proactive.py nakshatra/rate_limit.py tests/test_tenancy_isolation.py
git commit -m "feat(tenancy): isolate session memory, alerts, remedies, and rate limits"
```

---

### Task 5: FastAPI Unified Endpoints & AI Quota Enforcement

**Files:**
- Modify: `nakshatra/api.py` (`get_tenant_context`, `get_optional_user`, `GET /tenant/me`, `POST /auth/register`, `POST /auth/login`, `POST /auth/google`, `GET /auth/me`, `GET /usage/me`, `POST /billing/checkout`, `POST /billing/webhook`, and quota/tenant wiring in `/rag/*`, `/alerts/*`, `/remedies/*`)
- Test: `tests/test_auth_api.py`

**Interfaces:**
- Consumes: `default_tenant_registry`, `AuthStore`, `create_access_token`, `decode_access_token`, `verify_google_id_token`
- Produces:
  - `GET /tenant/me` -> `{tenant_id, display_name, rpm_limit, daily_ai_limit}`
  - `POST /auth/register`, `POST /auth/login`, `POST /auth/google` -> `{access_token, user, usage}`
  - `GET /auth/me` -> `{user, usage}`
  - `GET /usage/me` -> `UsageStatus`
  - `rag_ask` & `rag_ask_stream`: enforce `consume_ai_quota(f"{tenant.tenant_id}:user:{user.id}" or f"{tenant.tenant_id}:guest:{ip}", tier)` -> HTTP `429` when exhausted.

- [ ] **Step 1: Write the failing test**

```python
from fastapi.testclient import TestClient
from nakshatra.api import app

def test_tenant_auth_and_quota_api(monkeypatch):
    monkeypatch.setenv("FREE_USER_AI_DAILY_LIMIT", "1")
    c = TestClient(app)
    assert c.get("/tenant/me").json()["tenant_id"] == "default"
    reg = c.post("/auth/register", json={"email": "u@example.com", "password": "password123", "name": "U"})
    assert reg.status_code == 201
    tok = reg.json()["access_token"]
    me = c.get("/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert me.status_code == 200 and me.json()["user"]["email"] == "u@example.com"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_auth_api.py -v`
Expected: FAIL with `404 Not Found`

- [ ] **Step 3: Wire unified endpoints and quota gate in `nakshatra/api.py`**

Wire `get_tenant_context`, `get_optional_user`, `/tenant/me`, `/auth/*`, `/usage/me`, optional Stripe `/billing/*`, and quota/tenant isolation across `/rag/*`, `/alerts/*`, `/remedies/*`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_auth_api.py tests/test_rag_api_stream.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/api.py tests/test_auth_api.py
git commit -m "feat(api): wire unified multi-tenant auth, usage quotas, and billing routes"
```

---

### Task 6: Frontend Tenant Context, AuthModal, Usage Meter & PricingModal

**Files:**
- Create: `web/src/lib/tenant.ts`, `web/src/lib/authHelpers.ts`, `web/src/context/AuthContext.tsx`, `web/src/components/AuthModal.tsx`, `web/src/components/PricingModal.tsx`
- Modify: `web/src/lib/api.ts`, `web/src/components/Navbar.tsx`, `web/src/components/ConsultationView.tsx`, `web/src/app/layout.tsx`
- Test: `web/src/lib/tenant.test.ts`, `web/src/lib/auth.test.ts`

**Interfaces:**
- Consumes: `GET /api/py/tenant/me`, `POST /api/py/auth/*`, `GET /api/py/auth/me`, `POST /api/py/billing/checkout`
- Produces: `resolveTenantId()`, `getTenantHeaders()`, `useAuth()` hook, `AuthModal`, `PricingModal`, live AI usage bar in `ConsultationView`

- [ ] **Step 1: Write the failing tests**

```ts
// web/src/lib/tenant.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { resolveTenantIdFromParts } from "./tenant";
test("resolveTenantIdFromParts validates slugs", () => {
  assert.equal(resolveTenantIdFromParts({ queryTenant: "acme", storedTenant: null, envTenant: null }), "acme");
  assert.equal(resolveTenantIdFromParts({ queryTenant: "../bad", storedTenant: null, envTenant: null }), "default");
});
```

```ts
// web/src/lib/auth.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { formatUsageLabel } from "./authHelpers";
test("formatUsageLabel formats tiers", () => {
  assert.equal(formatUsageLabel({ tier: "guest", used_today: 1, daily_limit: 2, remaining: 1 }), "1 / 2 free trial readings left today");
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd web && node --experimental-strip-types --test src/lib/tenant.test.ts src/lib/auth.test.ts`
Expected: FAIL with module not found

- [ ] **Step 3: Implement frontend tenant & auth modules, modals, and UI wiring**

Implement `tenant.ts`, `authHelpers.ts`, `AuthContext.tsx`, `AuthModal.tsx` (Google + Email/Password), `PricingModal.tsx`, attach `X-Tenant-Id` + `Authorization: Bearer` in `api.ts`, show user/tenant badge in `Navbar.tsx`, and show live usage meter + `429` upgrade trigger in `ConsultationView.tsx`.

- [ ] **Step 4: Run frontend tests and Next.js build**

Run: `cd web && node --experimental-strip-types --test src/lib/tenant.test.ts src/lib/auth.test.ts && npx tsc --noEmit && npm run build`
Expected: PASS and 0 build errors

- [ ] **Step 5: Commit**

```bash
git add web/src/lib/tenant.ts web/src/lib/authHelpers.ts web/src/context/AuthContext.tsx web/src/components/AuthModal.tsx web/src/components/PricingModal.tsx web/src/lib/api.ts web/src/components/Navbar.tsx web/src/components/ConsultationView.tsx web/src/app/layout.tsx web/src/lib/tenant.test.ts web/src/lib/auth.test.ts
git commit -m "feat(web): add multi-tenant AuthModal, Google/Email auth, usage meter, and PricingModal"
```

---

## Final Verification

- [ ] Backend: `.venv/bin/ruff check nakshatra tests && .venv/bin/mypy nakshatra && .venv/bin/pytest tests/test_tenancy.py tests/test_auth_store.py tests/test_auth_tokens.py tests/test_tenancy_isolation.py tests/test_auth_api.py tests/test_rag_api_stream.py -q`
- [ ] Frontend: `cd web && node --experimental-strip-types --test src/lib/tenant.test.ts src/lib/auth.test.ts && npx tsc --noEmit && npm run build`
