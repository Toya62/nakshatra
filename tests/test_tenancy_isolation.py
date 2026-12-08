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


def test_rate_limit_isolated_per_tenant():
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
