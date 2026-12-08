"""Tenant-bound HMAC-SHA256 JWT tokens and Google ID token verification."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from pathlib import Path
from typing import Any

import httpx

from nakshatra.auth_store import UserRecord

logger = logging.getLogger(__name__)

_CACHED_DEV_SECRET: str | None = None
_WARNED_DEV_SECRET = False


def _get_jwt_secret() -> bytes:
    global _CACHED_DEV_SECRET, _WARNED_DEV_SECRET
    secret = os.environ.get("AUTH_JWT_SECRET") or os.environ.get("JWT_SECRET")
    if secret:
        return secret.encode("utf-8")
    if _CACHED_DEV_SECRET is None:
        secret_file = Path(os.environ.get("AUTH_JWT_SECRET_FILE", "data/.jwt_secret"))
        try:
            if secret_file.is_file():
                _CACHED_DEV_SECRET = secret_file.read_text(encoding="utf-8").strip()
            if not _CACHED_DEV_SECRET:
                secret_file.parent.mkdir(parents=True, exist_ok=True)
                _CACHED_DEV_SECRET = secrets.token_hex(32)
                secret_file.write_text(_CACHED_DEV_SECRET, encoding="utf-8")
        except OSError:
            _CACHED_DEV_SECRET = secrets.token_hex(32)
        if not _WARNED_DEV_SECRET:
            logger.warning(
                "AUTH_JWT_SECRET is not set; using local secret in %s.", secret_file
            )
            _WARNED_DEV_SECRET = True
    return _CACHED_DEV_SECRET.encode("utf-8")


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(text: str) -> bytes:
    pad = "=" * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def create_access_token(user: UserRecord, ttl_seconds: int = 604800) -> str:
    """Create a tenant-bound HS256 JWT access token."""
    now = int(time.time())
    header = _b64u_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload = _b64u_encode(
        json.dumps(
            {
                "sub": user.id,
                "tenant_id": user.tenant_id,
                "tier": user.tier,
                "email": user.email,
                "iat": now,
                "exp": now + ttl_seconds,
            },
            separators=(",", ":"),
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(_get_jwt_secret(), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64u_encode(sig)}"


def decode_access_token(
    token: str, expected_tenant_id: str | None = None
) -> dict[str, Any] | None:
    """Verify HS256 JWT signature, expiry, and optional tenant_id binding."""
    parts = (token or "").strip().split(".")
    if len(parts) != 3:
        return None
    header_b64, payload_b64, sig_b64 = parts
    try:
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(_get_jwt_secret(), signing_input, hashlib.sha256).digest()
        actual_sig = _b64u_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None
        claims = json.loads(_b64u_decode(payload_b64).decode("utf-8"))
    except Exception:
        return None
    if not isinstance(claims, dict):
        return None
    if int(claims.get("exp", 0)) <= int(time.time()):
        return None
    if expected_tenant_id is not None and claims.get("tenant_id") != expected_tenant_id:
        return None
    return claims


def verify_google_id_token(id_token: str, client_id: str | None = None) -> dict[str, Any]:
    """Verify a Google Sign-In ID token via Google's tokeninfo endpoint."""
    tok = (id_token or "").strip()
    if not tok:
        raise ValueError("Missing Google ID token.")
    resp = httpx.get(
        "https://oauth2.googleapis.com/tokeninfo",
        params={"id_token": tok},
        timeout=8.0,
    )
    if resp.status_code != 200:
        raise ValueError("Invalid Google ID token.")
    data = resp.json()
    expected_aud = (client_id or os.environ.get("GOOGLE_OAUTH_CLIENT_ID") or "").strip()
    if expected_aud and data.get("aud") != expected_aud:
        raise ValueError("Google ID token audience mismatch.")
    if str(data.get("email_verified", "")).lower() != "true":
        raise ValueError("Google account email is not verified.")
    if not data.get("email") or not data.get("sub"):
        raise ValueError("Google ID token missing required claims.")
    return {
        "sub": str(data["sub"]),
        "email": str(data["email"]).lower(),
        "name": str(data.get("name") or ""),
    }
