"""Tests for tenant-scoped SQLite AuthStore, password hashing, Google upsert, and atomic AI quotas."""

from __future__ import annotations

import pytest

from nakshatra.auth_store import AuthStore


def test_tenant_scoped_users_and_password_auth(tmp_path):
    store = AuthStore(tmp_path / "test.db")
    ua = store.create_user("same@example.com", "pass-12345", name="Aarav", tenant_id="tenant-a")
    ub = store.create_user("same@example.com", "pass-67890", name="Bina", tenant_id="tenant-b")

    assert ua.id != ub.id
    assert ua.tier == "free"
    assert store.authenticate_password("same@example.com", "pass-12345", tenant_id="tenant-a").id == ua.id
    assert store.authenticate_password("same@example.com", "wrong-pass", tenant_id="tenant-a") is None
    assert store.authenticate_password("same@example.com", "pass-12345", tenant_id="tenant-b") is None
    assert store.get_user(ua.id, tenant_id="tenant-b") is None

    with pytest.raises(ValueError, match="already exists"):
        store.create_user("same@example.com", "another-pass", tenant_id="tenant-a")


def test_google_user_upsert_and_tier_upgrade(tmp_path):
    store = AuthStore(tmp_path / "test.db")
    u1 = store.upsert_google_user("g@example.com", "Gita", "google-sub-1", tenant_id="default")
    u2 = store.upsert_google_user("g@example.com", "Gita Devi", "google-sub-1", tenant_id="default")
    assert u1.id == u2.id
    assert u2.name == "Gita Devi"
    assert u2.provider == "google"

    store.set_user_tier(u1.id, "pro", tenant_id="default", stripe_customer_id="cus_123")
    upgraded = store.get_user(u1.id, tenant_id="default")
    assert upgraded is not None
    assert upgraded.tier == "pro"


def test_atomic_daily_ai_quota_by_tier(tmp_path, monkeypatch):
    monkeypatch.setenv("FREE_USER_AI_DAILY_LIMIT", "3")
    monkeypatch.setenv("FREE_GUEST_AI_DAILY_LIMIT", "2")
    store = AuthStore(tmp_path / "test.db")

    for i in range(3):
        ok, status = store.consume_ai_quota("default:user:u1", "free")
        assert ok is True
        assert status.used_today == i + 1
        assert status.remaining == 3 - (i + 1)

    ok_over, status_over = store.consume_ai_quota("default:user:u1", "free")
    assert ok_over is False
    assert status_over.remaining == 0

    # Guest limit is separate and defaults to 2
    ok_g1, _ = store.consume_ai_quota("default:guest:1.2.3.4", "guest")
    ok_g2, _ = store.consume_ai_quota("default:guest:1.2.3.4", "guest")
    ok_g3, g_status = store.consume_ai_quota("default:guest:1.2.3.4", "guest")
    assert (ok_g1, ok_g2, ok_g3) == (True, True, False)
    assert g_status.daily_limit == 2


def test_saved_charts_crud_and_isolation(tmp_path):
    store = AuthStore(tmp_path / "charts.db")
    u1 = store.create_user("u1@example.com", "password123", tenant_id="default")
    u2 = store.create_user("u2@example.com", "password123", tenant_id="default")

    birth = {
        "year": 1992, "month": 7, "day": 15, "hour": 10, "minute": 30,
        "latitude": 27.7172, "longitude": 85.324, "timezone": "Asia/Kathmandu",
        "place_name": "Kathmandu",
    }
    saved = store.save_chart(u1.id, "My Chart", birth, tenant_id="default")
    assert saved.label == "My Chart"
    assert len(store.list_saved_charts(u1.id, tenant_id="default")) == 1
    assert store.list_saved_charts(u2.id, tenant_id="default") == []

    # User 2 cannot delete User 1's chart
    assert store.delete_chart(u2.id, saved.id, tenant_id="default") is False
    assert store.delete_chart(u1.id, saved.id, tenant_id="default") is True
    assert store.list_saved_charts(u1.id, tenant_id="default") == []
