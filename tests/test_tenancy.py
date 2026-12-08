"""Tests for multi-tenant registry, slug validation, and header/key resolution."""

from __future__ import annotations

import hashlib

import pytest
from fastapi import HTTPException

from nakshatra.tenancy import TenantConfig, TenantRegistry, validate_tenant_id


def test_validate_tenant_id_accepts_valid_and_rejects_traversal():
    assert validate_tenant_id("default") == "default"
    assert validate_tenant_id("acme-astro") == "acme-astro"
    for bad in ("../admin", "foo/bar", "UPPER", "", "a" * 50, "-leading"):
        with pytest.raises(HTTPException) as exc:
            validate_tenant_id(bad)
        assert exc.value.status_code == 400


def test_default_tenant_when_not_required(monkeypatch):
    monkeypatch.delenv("MULTI_TENANT_REQUIRED", raising=False)
    reg = TenantRegistry()
    ctx = reg.resolve_from_headers(
        host="localhost:3000", x_tenant_id=None, x_api_key=None, authorization=None
    )
    assert ctx.tenant_id == "default"
    assert ctx.config.display_name == "Nakshatra"


def test_multi_tenant_required_rejects_missing_or_unknown(monkeypatch):
    monkeypatch.setenv("MULTI_TENANT_REQUIRED", "true")
    reg = TenantRegistry(tenants={"acme": TenantConfig(tenant_id="acme", display_name="Acme")})
    with pytest.raises(HTTPException) as exc:
        reg.resolve_from_headers(host=None, x_tenant_id=None, x_api_key=None, authorization=None)
    assert exc.value.status_code == 401

    with pytest.raises(HTTPException) as exc2:
        reg.resolve_from_headers(host=None, x_tenant_id="unknown", x_api_key=None, authorization=None)
    assert exc2.value.status_code == 404


def test_protected_tenant_requires_valid_api_key():
    key_hash = hashlib.sha256(b"secret-123").hexdigest()
    reg = TenantRegistry(
        tenants={
            "acme": TenantConfig(
                tenant_id="acme",
                display_name="Acme Jyotish",
                api_key_hashes=[key_hash],
            )
        }
    )
    with pytest.raises(HTTPException) as missing:
        reg.resolve_from_headers(host=None, x_tenant_id="acme", x_api_key=None, authorization=None)
    assert missing.value.status_code == 401

    with pytest.raises(HTTPException) as wrong:
        reg.resolve_from_headers(host=None, x_tenant_id="acme", x_api_key="wrong", authorization=None)
    assert wrong.value.status_code == 403

    ctx = reg.resolve_from_headers(
        host=None, x_tenant_id="acme", x_api_key="secret-123", authorization=None
    )
    assert ctx.tenant_id == "acme"
    assert ctx.authenticated is True


def test_subdomain_resolution(monkeypatch):
    monkeypatch.setenv("TENANT_BASE_DOMAIN", "nakshatra.app")
    reg = TenantRegistry(tenants={"vedic": TenantConfig(tenant_id="vedic", display_name="Vedic")})
    ctx = reg.resolve_from_headers(
        host="vedic.nakshatra.app:443", x_tenant_id=None, x_api_key=None, authorization=None
    )
    assert ctx.tenant_id == "vedic"
