"""Tests for tenant-level isolation in session memory, remedy plans, alerts, and rate limiting."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from nakshatra.ai.memory import SessionMemoryStore
from nakshatra.ai.proactive import get_remedy_plan, save_remedy_plan
from nakshatra.rate_limit import RateLimitMiddleware
from nakshatra.tenancy import TenantConfig, TenantRegistry


def test_session_memory_and_remedy_plan_isolated_by_tenant():
    store = SessionMemoryStore()
    store.append_turn("s1", "h1", "Career?", "Strong 10th house.", tenant_id="tenant-a")
    assert len(store.get_merged_history("s1", "h1", tenant_id="tenant-a")) == 2
    assert store.get_merged_history("s1", "h1", tenant_id="tenant-b") == []

    save_remedy_plan("s1", "h1", {"items": ["chant"]}, tenant_id="tenant-a")
    assert get_remedy_plan("s1", "h1", tenant_id="tenant-a") == {"items": ["mantra" if False else "chant"]}
    assert get_remedy_plan("s1", "h1", tenant_id="tenant-b") is None


def test_rate_limit_isolated_per_tenant(monkeypatch):
    # The suite disables rate limiting globally (RATE_LIMIT_PER_MINUTE=0
    # in conftest), so set a nonzero global limit here or the tenant
    # limits below would never apply.
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "60")
    reg = TenantRegistry(
        tenants={
            "a": TenantConfig(tenant_id="a", rpm_limit=1),
            "b": TenantConfig(tenant_id="b", rpm_limit=2),
        }
    )
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware, registry=reg)

    @app.get("/ping")
    def ping():
        return {"ok": True}

    client = TestClient(app)
    assert client.get("/ping", headers={"X-Tenant-Id": "a"}).status_code == 200
    assert client.get("/ping", headers={"X-Tenant-Id": "a"}).status_code == 429
    assert client.get("/ping", headers={"X-Tenant-Id": "b"}).status_code == 200
    assert client.get("/ping", headers={"X-Tenant-Id": "b"}).status_code == 200
    assert client.get("/ping", headers={"X-Tenant-Id": "b"}).status_code == 429


def test_rate_limit_global_disable_wins_over_tenant_config(monkeypatch):
    # Regression test for CI #116: with RATE_LIMIT_PER_MINUTE=0 the
    # tenant config must not silently re-enable limiting. Before the fix
    # dispatch overwrote the disabled global limit with the tenant
    # default of 60 rpm, so the full suite tripped the limiter mid-run.
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "0")
    reg = TenantRegistry(
        tenants={"a": TenantConfig(tenant_id="a", rpm_limit=1)}
    )
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware, registry=reg)

    @app.get("/ping")
    def ping():
        return {"ok": True}

    client = TestClient(app)
    for _ in range(5):
        assert client.get("/ping", headers={"X-Tenant-Id": "a"}).status_code == 200
