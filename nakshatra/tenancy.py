"""Multi-tenant configuration, slug validation, and request resolution."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, Field

_TENANT_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")


def validate_tenant_id(tenant_id: str) -> str:
    """Validate and return a safe tenant slug; raise HTTP 400 on invalid input."""
    cleaned = (tenant_id or "").strip()
    if not _TENANT_SLUG_RE.match(cleaned):
        raise HTTPException(
            status_code=400,
            detail="Invalid tenant identifier. Use lowercase alphanumeric characters and hyphens.",
        )
    return cleaned


class TenantConfig(BaseModel):
    """Per-tenant configuration and rate/AI limits."""

    tenant_id: str
    display_name: str = "Nakshatra"
    rpm_limit: int = 60
    daily_ai_limit: int = 200
    ai_model: str | None = None
    system_prompt_prefix: str = ""
    api_key_hashes: list[str] = Field(default_factory=list)
    enabled: bool = True


class TenantContext(BaseModel):
    """Resolved tenant context attached to an incoming request."""

    tenant_id: str
    config: TenantConfig
    authenticated: bool = False


class TenantRegistry:
    """Registry of configured tenants with header/subdomain/API-key resolution."""

    def __init__(self, tenants: dict[str, TenantConfig] | None = None) -> None:
        self._tenants: dict[str, TenantConfig] = {
            "default": TenantConfig(tenant_id="default", display_name="Nakshatra")
        }
        if tenants:
            for tid, cfg in tenants.items():
                safe_tid = validate_tenant_id(tid)
                self._tenants[safe_tid] = cfg

    def get(self, tenant_id: str) -> TenantConfig | None:
        return self._tenants.get(tenant_id)

    @classmethod
    def from_env(cls) -> TenantRegistry:
        """Load tenant definitions from TENANTS_FILE or TENANTS_JSON."""
        raw_data: dict[str, Any] = {}
        tenants_file = os.environ.get("TENANTS_FILE")
        tenants_json = os.environ.get("TENANTS_JSON")
        if tenants_file:
            path = Path(tenants_file)
            if not path.is_file():
                raise ValueError(f"TENANTS_FILE does not exist: {tenants_file}")
            raw_data = json.loads(path.read_text(encoding="utf-8"))
        elif tenants_json:
            raw_data = json.loads(tenants_json)

        if not isinstance(raw_data, dict):
            raise ValueError("Tenant configuration must be a JSON object keyed by tenant_id")

        parsed: dict[str, TenantConfig] = {}
        for tid, cfg in raw_data.items():
            if isinstance(cfg, dict):
                parsed[tid] = TenantConfig(tenant_id=tid, **cfg)
        return cls(tenants=parsed)

    @staticmethod
    def _extract_subdomain_tenant(host: str | None) -> str | None:
        base_domain = (os.environ.get("TENANT_BASE_DOMAIN") or "").strip().lower()
        if not host or not base_domain:
            return None
        hostname = host.split(":", 1)[0].strip().lower()
        suffix = f".{base_domain}"
        if hostname.endswith(suffix):
            sub = hostname[: -len(suffix)]
            if sub and "." not in sub:
                return sub
        return None

    def resolve_from_headers(
        self,
        host: str | None,
        x_tenant_id: str | None,
        x_api_key: str | None,
        authorization: str | None,
    ) -> TenantContext:
        """Resolve tenant context from headers and enforce tenant API keys if configured."""
        required = os.environ.get("MULTI_TENANT_REQUIRED", "").lower().strip() in (
            "1",
            "true",
            "yes",
        )
        raw_tid = (x_tenant_id or "").strip() or self._extract_subdomain_tenant(host)
        if not raw_tid:
            if required:
                raise HTTPException(status_code=401, detail="Tenant identifier required.")
            raw_tid = "default"

        tid = validate_tenant_id(raw_tid)
        cfg = self._tenants.get(tid)
        if cfg is None:
            if required or tid != "default":
                raise HTTPException(status_code=404, detail=f"Unknown tenant: {tid}")
            cfg = TenantConfig(tenant_id="default", display_name="Nakshatra")
        if not cfg.enabled:
            raise HTTPException(status_code=403, detail="Tenant is disabled.")

        authenticated = False
        if cfg.api_key_hashes:
            presented = (x_api_key or "").strip()
            if not presented and authorization and authorization.lower().startswith("apikey "):
                presented = authorization[7:].strip()
            if not presented:
                raise HTTPException(status_code=401, detail="Tenant API key required.")
            presented_hash = hashlib.sha256(presented.encode("utf-8")).hexdigest()
            if not any(hmac.compare_digest(presented_hash, h) for h in cfg.api_key_hashes):
                raise HTTPException(status_code=403, detail="Invalid tenant API key.")
            authenticated = True

        return TenantContext(tenant_id=tid, config=cfg, authenticated=authenticated)


default_tenant_registry = TenantRegistry.from_env()
