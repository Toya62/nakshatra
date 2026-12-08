# Multi-Tenant Architecture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add strict, backwards-compatible multi-tenant isolation, per-tenant configuration/branding, and per-tenant rate/AI quotas across the Nakshatra FastAPI backend and Next.js frontend.

**Architecture:** Introduce a `TenantRegistry` + FastAPI `get_tenant_context` dependency that resolves `tenant_id` from `X-Tenant-Id`, subdomain (`Host`), or `X-API-Key` / `Authorization: Bearer` token, defaulting to `"default"` when `MULTI_TENANT_REQUIRED=false`. Partition all stateful stores (`SessionMemoryStore`, proactive `alert_snapshots`, `remedy_plans`, and `RateLimitMiddleware`) by `tenant_id`, expose `GET /tenant/me` for safe public config, and propagate `X-Tenant-Id` from the Next.js client (`api.ts`).

**Tech Stack:** Python 3.11, FastAPI, Pydantic v2, Starlette middleware, pytest, TypeScript, Next.js 16 (`node:test`).

**Spec:** Requested inline via `/writing-plans multi tenant` against `main` (`6e800cf`).

## Global Constraints

- Single-tenant backwards compatibility: when `MULTI_TENANT_REQUIRED` is unset or `false`, requests without tenant headers resolve to `tenant_id="default"`.
- Zero cross-tenant data leakage: identical `session_id` + `chart_hash` under two different `tenant_id` values must never share memory, alerts, or remedy plans.
- Slug safety: `tenant_id` must match `^[a-z0-9][a-z0-9-]{0,47}$`; reject path-traversal or uppercase/special characters with HTTP `400`.
- No secrets in public responses or logs: `GET /tenant/me` must never expose `api_key_hashes` or internal router keys.
- No em-dashes in user-facing UI strings or error messages.

## Review Focus

- Cross-tenant `session_id` collision: two tenants both sending `session_id="default-session"` must get completely isolated chat history, alerts, and remedy plans.
- Spoofed `X-Tenant-Id` on protected tenants: if a tenant configures `api_key_hashes`, sending `X-Tenant-Id` without a matching `X-API-Key` / Bearer token must return `401` (missing) or `403` (wrong key).
- Path-traversal / malformed `tenant_id` (e.g. `../etc`, `foo/bar`, empty string): must fail with `400` before touching any file path or dict key.
- Per-tenant rate limit isolation: Tenant A exhausting its `rpm_limit` must return `429` for Tenant A only, leaving Tenant B unaffected even from the same proxy IP.
- Missing/invalid `TENANTS_FILE` JSON on startup or reload: must fail fast with a clear `ValueError` rather than silently falling back to open access.

---

### Task 1: Tenant Registry & Request Resolution

**Files:**
- Create: `nakshatra/tenancy.py`
- Test: `tests/test_tenancy.py`

**Interfaces:**
- Consumes: `os.environ` (`MULTI_TENANT_REQUIRED`, `TENANTS_FILE`, `TENANTS_JSON`), `starlette.requests.Request`
- Produces:
  - `TenantConfig(BaseModel)`: `tenant_id: str`, `display_name: str = "Nakshatra"`, `rpm_limit: int = 60`, `daily_ai_limit: int = 200`, `ai_model: str | None = None`, `system_prompt_prefix: str = ""`, `api_key_hashes: list[str] = []`, `enabled: bool = True`
  - `TenantContext(BaseModel)`: `tenant_id: str`, `config: TenantConfig`, `authenticated: bool`
  - `TenantRegistry`: `.get(tenant_id: str) -> TenantConfig | None`, `.resolve_from_headers(host: str | None, x_tenant_id: str | None, x_api_key: str | None, authorization: str | None) -> TenantContext`, `.from_env() -> TenantRegistry`
  - `validate_tenant_id(tenant_id: str) -> str`
  - `default_tenant_registry: TenantRegistry`

- [ ] **Step 1: Write the failing test**

```python
import hashlib
import pytest
from fastapi import HTTPException
from nakshatra.tenancy import TenantConfig, TenantRegistry, validate_tenant_id

def test_validate_tenant_id_rejects_traversal():
    assert validate_tenant_id("acme-astro") == "acme-astro"
    with pytest.raises(HTTPException) as exc:
        validate_tenant_id("../admin")
    assert exc.value.status_code == 400

def test_default_tenant_when_not_required(monkeypatch):
    monkeypatch.delenv("MULTI_TENANT_REQUIRED", raising=False)
    reg = TenantRegistry()
    ctx = reg.resolve_from_headers(host="localhost:3000", x_tenant_id=None, x_api_key=None, authorization=None)
    assert ctx.tenant_id == "default"

def test_protected_tenant_requires_valid_api_key():
    key_hash = hashlib.sha256(b"secret-123").hexdigest()
    reg = TenantRegistry(tenants={"acme": TenantConfig(tenant_id="acme", display_name="Acme Jyotish", api_key_hashes=[key_hash])})
    with pytest.raises(HTTPException) as exc:
        reg.resolve_from_headers(host=None, x_tenant_id="acme", x_api_key=None, authorization=None)
    assert exc.value.status_code == 401
    ctx = reg.resolve_from_headers(host=None, x_tenant_id="acme", x_api_key="secret-123", authorization=None)
    assert ctx.tenant_id == "acme"
    assert ctx.authenticated is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_tenancy.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'nakshatra.tenancy'`

- [ ] **Step 3: Implement `nakshatra/tenancy.py`**

Implement `validate_tenant_id`, `TenantConfig`, `TenantContext`, `TenantRegistry` (supporting `TENANTS_JSON`, `TENANTS_FILE`, subdomain extraction when `TENANT_BASE_DOMAIN` is set, SHA-256 constant-time key verification via `hmac.compare_digest`, and strict `MULTI_TENANT_REQUIRED` enforcement).

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_tenancy.py -v`
Expected: PASS (all cases green)

- [ ] **Step 5: Commit**

```bash
git add nakshatra/tenancy.py tests/test_tenancy.py
git commit -m "feat(tenancy): add TenantRegistry and header/key resolution"
```

---

### Task 2: Tenant-Scoped Session Memory & Proactive State

**Files:**
- Modify: `nakshatra/ai/memory.py:44-136`
- Modify: `nakshatra/ai/proactive.py` (snapshot & remedy plan store keys + file path)
- Test: `tests/test_tenancy_isolation.py`

**Interfaces:**
- Consumes: `tenant_id: str = "default"`
- Produces:
  - `SessionMemoryStore.get_merged_history(session_id: str | None, chart_hash: str, client_history: list[dict[str, Any]] | None = None, tenant_id: str = "default") -> list[dict[str, str]]`
  - `SessionMemoryStore.append_turn(session_id: str | None, chart_hash: str, question: str, answer: str, tenant_id: str = "default") -> None`
  - `acknowledge_alerts(session_id: str, chart_hash: str, snapshot: dict[str, Any], tenant_id: str = "default") -> bool`
  - `save_remedy_plan(session_id: str, chart_hash: str, plan: dict[str, Any], tenant_id: str = "default") -> None`
  - `get_remedy_plan(session_id: str, chart_hash: str, tenant_id: str = "default") -> dict[str, Any] | None`

- [ ] **Step 1: Write the failing test**

```python
from nakshatra.ai.memory import SessionMemoryStore
from nakshatra.ai.proactive import save_remedy_plan, get_remedy_plan

def test_session_memory_isolated_by_tenant():
    store = SessionMemoryStore()
    store.append_turn("s1", "hashA", "Q1?", "A1", tenant_id="tenant-a")
    hist_a = store.get_merged_history("s1", "hashA", tenant_id="tenant-a")
    hist_b = store.get_merged_history("s1", "hashA", tenant_id="tenant-b")
    assert len(hist_a) == 2
    assert hist_b == []

def test_remedy_plan_isolated_by_tenant():
    save_remedy_plan("s1", "hashA", {"items": ["chant"]}, tenant_id="tenant-a")
    assert get_remedy_plan("s1", "hashA", tenant_id="tenant-a") == {"items": ["chant"]}
    assert get_remedy_plan("s1", "hashA", tenant_id="tenant-b") is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_tenancy_isolation.py -v`
Expected: FAIL with `TypeError: unexpected keyword argument 'tenant_id'`

- [ ] **Step 3: Update `nakshatra/ai/memory.py` and `nakshatra/ai/proactive.py`**

Key `SessionMemoryStore._sessions` by `f"{tenant_id}:{session_id}"`, and key `proactive.py` snapshot/remedy stores by `(tenant_id, session_id, chart_hash)` with `tenant_id: str = "default"` default so existing callers remain backwards-compatible.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_tenancy_isolation.py tests/test_ai_trust.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/ai/memory.py nakshatra/ai/proactive.py tests/test_tenancy_isolation.py
git commit -m "feat(tenancy): isolate session memory, alerts, and remedy plans per tenant"
```

---

### Task 3: Per-Tenant Rate Limiting & Daily AI Quota

**Files:**
- Modify: `nakshatra/rate_limit.py:20-95`
- Create: `nakshatra/ai/quota.py`
- Test: `tests/test_tenant_rate_limit.py`

**Interfaces:**
- Consumes: `default_tenant_registry` from `nakshatra/tenancy.py`
- Produces:
  - `RateLimitMiddleware`: keys sliding window by `f"{tenant_id}:{client_ip}"` and applies `tenant.config.rpm_limit`
  - `TenantQuotaTracker`: `.check_and_increment(tenant_id: str, daily_limit: int) -> tuple[bool, int]` (returns `(allowed, remaining)`)

- [ ] **Step 1: Write the failing test**

```python
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nakshatra.rate_limit import RateLimitMiddleware
from nakshatra.tenancy import TenantConfig, TenantRegistry
from nakshatra.ai.quota import TenantQuotaTracker

def test_rate_limit_isolated_per_tenant():
    reg = TenantRegistry(tenants={
        "a": TenantConfig(tenant_id="a", rpm_limit=1),
        "b": TenantConfig(tenant_id="b", rpm_limit=2),
    })
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware, registry=reg)

    @app.get("/ping")
    def ping():
        return {"ok": True}

    client = TestClient(app)
    assert client.get("/ping", headers={"X-Tenant-Id": "a"}).status_code == 200
    assert client.get("/ping", headers={"X-Tenant-Id": "a"}).status_code == 429
    assert client.get("/ping", headers={"X-Tenant-Id": "b"}).status_code == 200

def test_daily_ai_quota_enforced():
    tracker = TenantQuotaTracker()
    assert tracker.check_and_increment("a", daily_limit=1) == (True, 0)
    assert tracker.check_and_increment("a", daily_limit=1) == (False, 0)
    assert tracker.check_and_increment("b", daily_limit=1) == (True, 0)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_tenant_rate_limit.py -v`
Expected: FAIL with `ModuleNotFoundError` / `TypeError`

- [ ] **Step 3: Implement `nakshatra/ai/quota.py` and update `nakshatra/rate_limit.py`**

Add `TenantQuotaTracker` (UTC-day reset, thread-safe lock) in `nakshatra/ai/quota.py` and inject `registry` into `RateLimitMiddleware` (falling back to `default_tenant_registry` and global `self.rpm` when `requests_per_minute` override is passed in tests).

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_tenant_rate_limit.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/rate_limit.py nakshatra/ai/quota.py tests/test_tenant_rate_limit.py
git commit -m "feat(tenancy): add per-tenant rate limits and daily AI quota tracker"
```

---

### Task 4: FastAPI Tenant Dependency & Endpoint Wiring

**Files:**
- Modify: `nakshatra/api.py` (dependency `get_tenant_context`, `GET /tenant/me`, `/rag/ask`, `/rag/ask/stream`, `/alerts/*`, `/remedies/*`)
- Test: `tests/test_tenant_api.py`

**Interfaces:**
- Consumes: `default_tenant_registry`, `TenantContext` (`nakshatra/tenancy.py`), `default_quota_tracker` (`nakshatra/ai/quota.py`)
- Produces:
  - `GET /tenant/me` -> `{"tenant_id": str, "display_name": str, "rpm_limit": int, "daily_ai_limit": int}` (no `api_key_hashes`)
  - All `/rag/*`, `/alerts/*`, `/remedies/*` endpoints pass `tenant.tenant_id` into memory, alerts, remedy plans, and quota checks.

- [ ] **Step 1: Write the failing test**

```python
from fastapi.testclient import TestClient
from nakshatra.api import app

def test_tenant_me_hides_secrets_and_isolates_remedies():
    client = TestClient(app)
    res = client.get("/tenant/me")
    assert res.status_code == 200
    body = res.json()
    assert body["tenant_id"] == "default"
    assert "api_key_hashes" not in body
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_tenant_api.py -v`
Expected: FAIL with `404 Not Found` on `/tenant/me`

- [ ] **Step 3: Wire `get_tenant_context` and `GET /tenant/me` in `nakshatra/api.py`**

Add `get_tenant_context(request: Request, x_tenant_id: str | None = Header(default=None), x_api_key: str | None = Header(default=None), authorization: str | None = Header(default=None)) -> TenantContext`, enforce `default_quota_tracker.check_and_increment(...)` in `rag_ask` and `rag_ask_stream` (returning `429` on exhaustion), and pass `tenant_id=tenant.tenant_id` to `default_session_memory`, `acknowledge_alerts`, `save_remedy_plan`, and `get_remedy_plan`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_tenant_api.py tests/test_rag_api_stream.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/api.py tests/test_tenant_api.py
git commit -m "feat(api): wire TenantContext, /tenant/me, and AI quota enforcement"
```

---

### Task 5: Frontend Tenant Resolution, Header Propagation & Brand Badge

**Files:**
- Create: `web/src/lib/tenant.ts`
- Modify: `web/src/lib/api.ts` (inject `X-Tenant-Id` header on all requests + `fetchTenantInfo`)
- Modify: `web/src/components/Navbar.tsx` (show non-default tenant `display_name` badge)
- Test: `web/src/lib/tenant.test.ts`

**Interfaces:**
- Consumes: `window.location`, `NEXT_PUBLIC_TENANT_ID`, `GET /api/py/tenant/me`
- Produces:
  - `resolveTenantId(): string`
  - `getTenantHeaders(): Record<string, string>`

- [ ] **Step 1: Write the failing test**

```ts
import test from "node:test";
import assert from "node:assert/strict";
import { resolveTenantIdFromParts } from "./tenant";

test("resolveTenantIdFromParts prefers query, then storage, then env, else default", () => {
  assert.equal(resolveTenantIdFromParts({ queryTenant: "acme", storedTenant: "beta", envTenant: "gamma" }), "acme");
  assert.equal(resolveTenantIdFromParts({ queryTenant: null, storedTenant: "beta", envTenant: "gamma" }), "beta");
  assert.equal(resolveTenantIdFromParts({ queryTenant: "../bad", storedTenant: null, envTenant: null }), "default");
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd web && node --experimental-strip-types --test src/lib/tenant.test.ts`
Expected: FAIL with module not found

- [ ] **Step 3: Implement `web/src/lib/tenant.ts`, update `web/src/lib/api.ts` and `web/src/components/Navbar.tsx`**

Implement slug-validated `resolveTenantIdFromParts` and `getTenantHeaders()`, merge `getTenantHeaders()` into `apiFetch` and `streamConsult` in `web/src/lib/api.ts`, and render a subtle tenant badge in `Navbar.tsx` when `tenant.tenant_id !== "default"`.

- [ ] **Step 4: Run frontend test and Next.js build**

Run: `cd web && node --experimental-strip-types --test src/lib/tenant.test.ts && npx tsc --noEmit && npm run build`
Expected: PASS and 0 build errors

- [ ] **Step 5: Commit**

```bash
git add web/src/lib/tenant.ts web/src/lib/tenant.test.ts web/src/lib/api.ts web/src/components/Navbar.tsx
git commit -m "feat(web): propagate X-Tenant-Id and display tenant brand badge"
```

---

## Final Verification

- [ ] Run backend suite: `.venv/bin/ruff check nakshatra tests && .venv/bin/mypy nakshatra && .venv/bin/pytest tests/test_tenancy.py tests/test_tenancy_isolation.py tests/test_tenant_rate_limit.py tests/test_tenant_api.py tests/test_rag_api_stream.py -q`
- [ ] Run frontend checks: `cd web && node --experimental-strip-types --test src/lib/tenant.test.ts && npx tsc --noEmit && npm run build`
