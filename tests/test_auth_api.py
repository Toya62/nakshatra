"""Integration tests for FastAPI tenant, auth, usage quota, and isolation endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from nakshatra.api import app


def test_tenant_me_and_register_login_flow(tmp_path, monkeypatch):
    from nakshatra import auth_store as auth_mod

    monkeypatch.setattr(auth_mod, "default_auth_store", auth_mod.AuthStore(tmp_path / "api.db"))
    monkeypatch.setenv("FREE_USER_AI_DAILY_LIMIT", "3")

    client = TestClient(app)
    t_res = client.get("/tenant/me")
    assert t_res.status_code == 200
    assert t_res.json()["tenant_id"] == "default"
    assert "api_key_hashes" not in t_res.json()

    reg = client.post(
        "/auth/register",
        json={"email": "seeker@example.com", "password": "password123", "name": "Seeker"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    assert reg.json()["user"]["tier"] == "free"
    assert reg.json()["usage"]["daily_limit"] == 3

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "seeker@example.com"

    bad_login = client.post(
        "/auth/login", json={"email": "seeker@example.com", "password": "wrong-password"}
    )
    assert bad_login.status_code == 401

    good_login = client.post(
        "/auth/login", json={"email": "seeker@example.com", "password": "password123"}
    )
    assert good_login.status_code == 200
    assert good_login.json()["access_token"]


def test_rag_ask_enforces_daily_quota(tmp_path, monkeypatch):
    from nakshatra import api as api_mod
    from nakshatra import auth_store as auth_mod
    from nakshatra.ai.synthesize import Answer

    store = auth_mod.AuthStore(tmp_path / "quota.db")
    monkeypatch.setattr(auth_mod, "default_auth_store", store)
    monkeypatch.setenv("FREE_GUEST_AI_DAILY_LIMIT", "1")

    class _StubService:
        def ask(self, *_a, **_kw):
            return (
                Answer(
                    question="q",
                    answer="Sun in 10th [1].",
                    citations=[],
                    model="stub",
                ),
                [],
            )

        def retrieval_mode(self, *_a, **_kw):
            return "bm25-only"

    monkeypatch.setattr(api_mod, "_rag_service", _StubService())
    client = TestClient(app)

    r1 = client.post("/rag/ask", json={"question": "Career?"})
    assert r1.status_code == 200
    r2 = client.post("/rag/ask", json={"question": "Career?"})
    assert r2.status_code == 429
    assert "daily" in r2.json()["detail"].lower() or "limit" in r2.json()["detail"].lower()
