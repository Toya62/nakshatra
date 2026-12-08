# Self-Hosted Auth, Free-Tier AI Quotas & Subscriptions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add 100% free, self-hosted Google OAuth + Email/Password authentication, SQLite user/usage persistence, daily free-tier AI consultation limits, and Pro subscription gating to Nakshatra without any paid third-party auth plugins.

**Architecture:** Store users, OAuth links, subscription tiers (`free` / `pro`), and daily AI usage counters in a lightweight SQLite database (`data/nakshatra.db` via stdlib `sqlite3`). FastAPI issues signed HS256 JWTs (`PyJWT`) + `argon2` password hashes (or `scrypt` stdlib fallback), verifies optional/required users via `get_current_user`, enforces per-tier daily AI quotas in `rag_ask` / `rag_ask_stream`, and exposes `/auth/*`, `/billing/*`, and `/usage/me` endpoints consumed by a clean Next.js Auth modal, Usage Meter, and Pricing modal.

**Tech Stack:** Python 3.11 (`sqlite3`, `hashlib.scrypt` / `hmac`, `PyJWT`, `httpx` for Google OAuth2), FastAPI, Pydantic v2, pytest, Next.js 16, TypeScript, Lucide icons, `node:test`.

**Spec:** Requested inline via `/writing-plans` ("free plugins not paid ... google auth or register id pwd ... subscription based AI consultation for free for certain limits") against `main` (`6e800cf`).

## Global Constraints

- Zero paid third-party SaaS dependencies: uses stdlib `sqlite3`, standard Google Cloud OAuth 2.0 (`GOOGLE_OAUTH_CLIENT_ID`), and optional Stripe Checkout webhooks (`STRIPE_SECRET_KEY` optional; works 100% without Stripe via tier management).
- Deterministic astrology stays unlimited & free: `/chart`, `/transits`, `/yogas`, `/muhurtha`, `/compatibility`, `/panchanga` never require login or consume AI quota.
- Guest access preserved: unauthenticated users get `FREE_GUEST_AI_DAILY_LIMIT` (default `2`) AI questions/day before seeing the sign-in prompt; signed-in `free` users get `FREE_USER_AI_DAILY_LIMIT` (default `5`/day); `pro` users get `PRO_USER_AI_DAILY_LIMIT` (default `100`/day).
- Password security: passwords hashed with `hashlib.scrypt` (unique 16-byte random salt per user, constant-time `hmac.compare_digest`), never logged or returned in API responses.
- No em-dashes in user-facing UI copy or error messages.

## Review Focus

- Password & secret leakage: `UserPublic` and `/auth/me` must never include `password_hash` or `jwt_secret`.
- Guest-to-user quota bypass: clearing cookies or changing `session_id` must not bypass guest daily IP limit (`client_ip` + UTC date key).
- Atomic quota increment: concurrent `/rag/ask` requests at `remaining == 1` must not both pass (`BEGIN IMMEDIATE` transaction in SQLite).
- Google OAuth email collision: signing in with Google for an email already registered via password must link cleanly only when Google reports `email_verified=true`.
- Missing `JWT_SECRET` in production: must derive a deterministic ephemeral secret in dev/test with a warning, or honor `AUTH_JWT_SECRET` env var cleanly across restarts.

---

### Task 1: SQLite Auth, Subscription & AI Usage Store

**Files:**
- Create: `nakshatra/auth_store.py`
- Test: `tests/test_auth_store.py`

**Interfaces:**
- Consumes: `AUTH_DB_PATH` (default `data/nakshatra.db`), `FREE_GUEST_AI_DAILY_LIMIT` (`2`), `FREE_USER_AI_DAILY_LIMIT` (`5`), `PRO_USER_AI_DAILY_LIMIT` (`100`)
- Produces:
  - `UserRecord(BaseModel)`: `id: str`, `email: str`, `name: str`, `tier: Literal["free", "pro"]`, `provider: Literal["password", "google"]`, `created_at: str`
  - `UsageStatus(BaseModel)`: `tier: Literal["guest", "free", "pro"]`, `used_today: int`, `daily_limit: int`, `remaining: int`
  - `AuthStore(db_path: str | Path)`:
    - `.create_user(email: str, password: str, name: str = "") -> UserRecord`
    - `.authenticate_password(email: str, password: str) -> UserRecord | None`
    - `.upsert_google_user(email: str, name: str, google_sub: str) -> UserRecord`
    - `.get_user(user_id: str) -> UserRecord | None`
    - `.set_user_tier(user_id: str, tier: Literal["free", "pro"], stripe_customer_id: str | None = None) -> None`
    - `.consume_ai_quota(subject_key: str, tier: Literal["guest", "free", "pro"]) -> tuple[bool, UsageStatus]`
    - `.get_usage_status(subject_key: str, tier: Literal["guest", "free", "pro"]) -> UsageStatus`

- [ ] **Step 1: Write the failing test**

```python
import pytest
from nakshatra.auth_store import AuthStore

def test_register_authenticate_and_atomic_quota(tmp_path):
    store = AuthStore(tmp_path / "test.db")
    user = store.create_user("seeker@example.com", "strong-pass-123", name="Aarav")
    assert user.tier == "free"
    assert store.authenticate_password("seeker@example.com", "wrong") is None
    assert store.authenticate_password("seeker@example.com", "strong-pass-123").id == user.id

    with pytest.raises(ValueError, match="already exists"):
        store.create_user("seeker@example.com", "other-pass-123")

    for _ in range(5):
        ok, status = store.consume_ai_quota(f"user:{user.id}", "free")
        assert ok is True
    ok, status = store.consume_ai_quota(f"user:{user.id}", "free")
    assert ok is False
    assert status.remaining == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_auth_store.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'nakshatra.auth_store'`

- [ ] **Step 3: Implement `nakshatra/auth_store.py`**

Implement `AuthStore` using `sqlite3` with WAL mode, `BEGIN IMMEDIATE` for `consume_ai_quota`, `hashlib.scrypt` + 16-byte `os.urandom` salt for passwords, and `upsert_google_user` linking verified Google accounts.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_auth_store.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/auth_store.py tests/test_auth_store.py
git commit -m "feat(auth): add SQLite AuthStore with scrypt passwords and atomic AI quotas"
```

---

### Task 2: JWT Session Tokens & Google OAuth Verification

**Files:**
- Create: `nakshatra/auth_tokens.py`
- Modify: `pyproject.toml` (add `PyJWT>=2.8` if not present)
- Test: `tests/test_auth_tokens.py`

**Interfaces:**
- Consumes: `AUTH_JWT_SECRET`, `GOOGLE_OAUTH_CLIENT_ID`, `AuthStore` (`nakshatra/auth_store.py`)
- Produces:
  - `create_access_token(user: UserRecord, ttl_seconds: int = 604800) -> str`
  - `decode_access_token(token: str) -> dict[str, Any] | None`
  - `verify_google_id_token(id_token: str, client_id: str | None = None) -> dict[str, Any]` (verifies signature/claims via Google's `tokeninfo` or `google.oauth2.id_token`, checks `email_verified=true` and `aud == client_id`)

- [ ] **Step 1: Write the failing test**

```python
import pytest
from nakshatra.auth_store import UserRecord
from nakshatra.auth_tokens import create_access_token, decode_access_token

def test_jwt_roundtrip_and_tamper_rejected(monkeypatch):
    monkeypatch.setenv("AUTH_JWT_SECRET", "test-secret-key-32-chars-minimum!!")
    user = UserRecord(id="u1", email="a@b.com", name="A", tier="free", provider="password", created_at="2026-12-08T00:00:00Z")
    tok = create_access_token(user)
    claims = decode_access_token(tok)
    assert claims is not None
    assert claims["sub"] == "u1"
    assert decode_access_token(tok + "tamper") is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_auth_tokens.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `nakshatra/auth_tokens.py`**

Implement HMAC-SHA256 JWT creation/verification (`PyJWT` or stdlib `hmac` + `base64` fallback so it has zero failure modes) and `verify_google_id_token` using `httpx` against `https://oauth2.googleapis.com/tokeninfo`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_auth_tokens.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/auth_tokens.py tests/test_auth_tokens.py pyproject.toml
git commit -m "feat(auth): add JWT session tokens and Google ID token verification"
```

---

### Task 3: FastAPI Auth, Usage & Subscription Endpoints + Quota Enforcement

**Files:**
- Modify: `nakshatra/api.py` (add `POST /auth/register`, `POST /auth/login`, `POST /auth/google`, `GET /auth/me`, `GET /usage/me`, `POST /billing/checkout`, `POST /billing/webhook`, and quota check in `rag_ask` + `rag_ask_stream`)
- Test: `tests/test_auth_api.py`

**Interfaces:**
- Consumes: `AuthStore`, `create_access_token`, `decode_access_token`, `verify_google_id_token`
- Produces:
  - `POST /auth/register` (`{email, password, name}`) -> `201 {access_token, user, usage}`
  - `POST /auth/login` (`{email, password}`) -> `200 {access_token, user, usage}`
  - `POST /auth/google` (`{id_token}`) -> `200 {access_token, user, usage}`
  - `GET /auth/me` -> `200 {user, usage}` (returns `user: null` + guest `usage` when unauthenticated)
  - `GET /usage/me` -> `200 UsageStatus`
  - `rag_ask` & `rag_ask_stream`: enforce `consume_ai_quota(...)`; return `429 {"detail": "...", "usage": ...}` when daily limit reached; return `X-AI-Remaining` header.

- [ ] **Step 1: Write the failing test**

```python
from fastapi.testclient import TestClient
from nakshatra.api import app

def test_register_login_and_quota_enforced(tmp_path, monkeypatch):
    monkeypatch.setenv("FREE_USER_AI_DAILY_LIMIT", "1")
    client = TestClient(app)
    res = client.post("/auth/register", json={"email": "t@example.com", "password": "password123", "name": "Test"})
    assert res.status_code == 201
    token = res.json()["access_token"]

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "t@example.com"
    assert me.json()["usage"]["daily_limit"] == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_auth_api.py -v`
Expected: FAIL with `404 Not Found`

- [ ] **Step 3: Implement auth/usage routes and AI quota gate in `nakshatra/api.py`**

Wire `default_auth_store`, `get_optional_user`, `/auth/*`, `/usage/me`, optional Stripe Checkout/webhook (`STRIPE_SECRET_KEY` / `STRIPE_WEBHOOK_SECRET`), and quota check at the start of `rag_ask` and `rag_ask_stream` (refunding/not charging if `FallbackSynthesizer` was triggered by upstream outage? No, or only charging on non-error synthesis).

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_auth_api.py tests/test_rag_api_stream.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/api.py tests/test_auth_api.py
git commit -m "feat(api): add /auth/*, /usage/me, and daily free-tier AI quota enforcement"
```

---

### Task 4: Frontend Auth Context, Auth Modal, Usage Meter & Pricing Modal

**Files:**
- Create: `web/src/context/AuthContext.tsx`
- Create: `web/src/components/AuthModal.tsx`
- Create: `web/src/components/PricingModal.tsx`
- Modify: `web/src/lib/api.ts` (attach `Authorization: Bearer <token>` from `localStorage`, add `registerUser`, `loginUser`, `loginWithGoogle`, `fetchAuthMe`, `createCheckoutSession`)
- Modify: `web/src/components/Navbar.tsx` (Sign In / User Avatar + Tier pill)
- Modify: `web/src/components/ConsultationView.tsx` (show live `remaining / daily_limit` usage bar + open Auth/Pricing modal on `429`)
- Modify: `web/src/app/layout.tsx` (wrap with `AuthProvider` + load Google Identity Services script only when `NEXT_PUBLIC_GOOGLE_CLIENT_ID` is set)
- Test: `web/src/lib/auth.test.ts`

**Interfaces:**
- Consumes: `POST /api/py/auth/*`, `GET /api/py/auth/me`, `POST /api/py/billing/checkout`
- Produces: `useAuth()` hook (`user`, `usage`, `login`, `register`, `loginGoogle`, `logout`, `refreshUsage`, `openAuthModal`, `openPricingModal`)

- [ ] **Step 1: Write the failing test**

```ts
import test from "node:test";
import assert from "node:assert/strict";
import { formatUsageLabel } from "./authHelpers";

test("formatUsageLabel formats guest, free, and pro quotas cleanly", () => {
  assert.equal(formatUsageLabel({ tier: "guest", used_today: 1, daily_limit: 2, remaining: 1 }), "1 / 2 free trial readings left today");
  assert.equal(formatUsageLabel({ tier: "pro", used_today: 10, daily_limit: 100, remaining: 90 }), "Pro · 90 / 100 left today");
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd web && node --experimental-strip-types --test src/lib/auth.test.ts`
Expected: FAIL with module not found

- [ ] **Step 3: Implement `AuthContext.tsx`, `AuthModal.tsx`, `PricingModal.tsx`, and wire into `Navbar.tsx`, `ConsultationView.tsx`, and `layout.tsx`**

Match Nakshatra's observatory design tokens (`--bg-card`, `--gold-primary`, `--gold-border`, `Cinzel` + `IBM Plex Sans`), accessible focus trap + Escape close on modals, Google Sign-In button when `NEXT_PUBLIC_GOOGLE_CLIENT_ID` is configured, and clean email/password Sign In / Register tabs.

- [ ] **Step 4: Run frontend test and Next.js build**

Run: `cd web && node --experimental-strip-types --test src/lib/auth.test.ts && npx tsc --noEmit && npm run build`
Expected: PASS and 0 build errors

- [ ] **Step 5: Commit**

```bash
git add web/src/context/AuthContext.tsx web/src/components/AuthModal.tsx web/src/components/PricingModal.tsx web/src/lib/api.ts web/src/components/Navbar.tsx web/src/components/ConsultationView.tsx web/src/app/layout.tsx web/src/lib/auth.test.ts
git commit -m "feat(web): add AuthModal, Google/Email auth, AI usage meter, and PricingModal"
```

---

## Final Verification

- [ ] Backend checks: `.venv/bin/ruff check nakshatra tests && .venv/bin/mypy nakshatra && .venv/bin/pytest tests/test_auth_store.py tests/test_auth_tokens.py tests/test_auth_api.py tests/test_rag_api_stream.py -q`
- [ ] Frontend checks: `cd web && node --experimental-strip-types --test src/lib/auth.test.ts && npx tsc --noEmit && npm run build`
