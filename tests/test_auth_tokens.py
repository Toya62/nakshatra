"""Tests for tenant-bound JWT tokens and Google ID token verification."""

from __future__ import annotations

import pytest

from nakshatra.auth_store import UserRecord
from nakshatra.auth_tokens import create_access_token, decode_access_token, verify_google_id_token


def test_jwt_roundtrip_tamper_and_cross_tenant_rejected(monkeypatch):
    monkeypatch.setenv("AUTH_JWT_SECRET", "test-secret-key-32-chars-minimum!!")
    user = UserRecord(
        id="u1",
        tenant_id="tenant-a",
        email="a@b.com",
        name="Aarav",
        tier="free",
        provider="password",
        created_at="2026-12-08T00:00:00Z",
    )
    tok = create_access_token(user)
    claims = decode_access_token(tok, expected_tenant_id="tenant-a")
    assert claims is not None
    assert claims["sub"] == "u1"
    assert claims["tenant_id"] == "tenant-a"
    assert decode_access_token(tok + "tamper", expected_tenant_id="tenant-a") is None
    assert decode_access_token(tok, expected_tenant_id="tenant-b") is None


def test_verify_google_id_token_validates_claims(monkeypatch):
    class _FakeResp:
        status_code = 200

        def json(self):
            return {
                "sub": "g-123",
                "email": "user@gmail.com",
                "email_verified": "true",
                "name": "Seeker",
                "aud": "client-id-1",
            }

    monkeypatch.setattr("nakshatra.auth_tokens.httpx.get", lambda *a, **kw: _FakeResp())
    claims = verify_google_id_token("fake-id-token", client_id="client-id-1")
    assert claims["email"] == "user@gmail.com"
    assert claims["sub"] == "g-123"

    with pytest.raises(ValueError, match="audience"):
        verify_google_id_token("fake-id-token", client_id="wrong-client")
