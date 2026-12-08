"""Tenant-scoped SQLite store for users, Google OAuth links, tiers, and AI quotas."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

TierType = Literal["free", "pro"]
UsageTierType = Literal["guest", "free", "pro"]
ProviderType = Literal["password", "google"]


def _hash_password(password: str, salt: bytes | None = None) -> str:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")
    raw_salt = salt if salt is not None else os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=raw_salt, n=16384, r=8, p=1)
    return f"{raw_salt.hex()}:{digest.hex()}"


def _verify_password(password: str, stored: str | None) -> bool:
    if not stored or ":" not in stored:
        return False
    salt_hex, digest_hex = stored.split(":", 1)
    try:
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return hmac.compare_digest(actual, expected)


def _daily_limit_for_tier(tier: UsageTierType) -> int:
    env_map = {
        "guest": ("FREE_GUEST_AI_DAILY_LIMIT", 2),
        "free": ("FREE_USER_AI_DAILY_LIMIT", 5),
        "pro": ("PRO_USER_AI_DAILY_LIMIT", 100),
    }
    var, default_val = env_map[tier]
    try:
        return max(0, int(os.environ.get(var, str(default_val))))
    except ValueError:
        return default_val


def _utc_day() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class UserRecord(BaseModel):
    """Public-safe user record (never includes password hashes)."""

    id: str
    tenant_id: str
    email: str
    name: str
    tier: TierType
    provider: ProviderType
    created_at: str


class UsageStatus(BaseModel):
    """Daily AI consultation quota snapshot."""

    tier: UsageTierType
    used_today: int
    daily_limit: int
    remaining: int


class SavedChartRecord(BaseModel):
    """Saved natal birth chart belonging to a user within a tenant."""

    id: str
    label: str
    birth: dict[str, Any]
    created_at: str


class AuthStore:
    """Thread-safe SQLite store for multi-tenant auth and AI quota accounting."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        raw_path = db_path or os.environ.get("AUTH_DB_PATH", "data/nakshatra.db")
        self._db_path = Path(raw_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path, timeout=10.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    email TEXT NOT NULL,
                    name TEXT NOT NULL DEFAULT '',
                    password_hash TEXT,
                    google_sub TEXT,
                    provider TEXT NOT NULL DEFAULT 'password',
                    tier TEXT NOT NULL DEFAULT 'free',
                    stripe_customer_id TEXT,
                    created_at TEXT NOT NULL,
                    UNIQUE(tenant_id, email)
                );
                CREATE TABLE IF NOT EXISTS ai_usage (
                    subject_key TEXT NOT NULL,
                    day_utc TEXT NOT NULL,
                    count INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY(subject_key, day_utc)
                );
                CREATE TABLE IF NOT EXISTS saved_charts (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    label TEXT NOT NULL,
                    birth_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_saved_charts_owner
                    ON saved_charts (tenant_id, user_id, created_at);
                """
            )

    @staticmethod
    def _row_to_user(row: sqlite3.Row) -> UserRecord:
        tier_val: TierType = "pro" if row["tier"] == "pro" else "free"
        prov_val: ProviderType = "google" if row["provider"] == "google" else "password"
        return UserRecord(
            id=str(row["id"]),
            tenant_id=str(row["tenant_id"]),
            email=str(row["email"]),
            name=str(row["name"]),
            tier=tier_val,
            provider=prov_val,
            created_at=str(row["created_at"]),
        )

    def create_user(
        self, email: str, password: str, name: str = "", tenant_id: str = "default"
    ) -> UserRecord:
        norm_email = email.strip().lower()
        if "@" not in norm_email:
            raise ValueError("Valid email address required.")
        pw_hash = _hash_password(password)
        uid = str(uuid.uuid4())
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            try:
                conn.execute(
                    """
                    INSERT INTO users (id, tenant_id, email, name, password_hash, provider, tier, created_at)
                    VALUES (?, ?, ?, ?, ?, 'password', 'free', ?)
                    """,
                    (uid, tenant_id, norm_email, name.strip(), pw_hash, now_iso),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("An account with this email already exists.") from exc
            row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
            assert row is not None
            return self._row_to_user(row)

    def authenticate_password(
        self, email: str, password: str, tenant_id: str = "default"
    ) -> UserRecord | None:
        norm_email = email.strip().lower()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE tenant_id = ? AND email = ?",
                (tenant_id, norm_email),
            ).fetchone()
            if row is None or not _verify_password(password, row["password_hash"]):
                return None
            return self._row_to_user(row)

    def upsert_google_user(
        self, email: str, name: str, google_sub: str, tenant_id: str = "default"
    ) -> UserRecord:
        norm_email = email.strip().lower()
        clean_name = name.strip()
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM users WHERE tenant_id = ? AND (google_sub = ? OR email = ?)",
                (tenant_id, google_sub, norm_email),
            ).fetchone()
            if existing is not None:
                conn.execute(
                    "UPDATE users SET google_sub = ?, name = COALESCE(NULLIF(?, ''), name), provider = 'google' WHERE id = ?",
                    (google_sub, clean_name, existing["id"]),
                )
                row = conn.execute("SELECT * FROM users WHERE id = ?", (existing["id"],)).fetchone()
                assert row is not None
                return self._row_to_user(row)

            uid = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO users (id, tenant_id, email, name, google_sub, provider, tier, created_at)
                VALUES (?, ?, ?, ?, ?, 'google', 'free', ?)
                """,
                (uid, tenant_id, norm_email, clean_name, google_sub, now_iso),
            )
            row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
            assert row is not None
            return self._row_to_user(row)

    def get_user(self, user_id: str, tenant_id: str = "default") -> UserRecord | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE id = ? AND tenant_id = ?",
                (user_id, tenant_id),
            ).fetchone()
            return self._row_to_user(row) if row is not None else None

    def set_user_tier(
        self,
        user_id: str,
        tier: TierType,
        tenant_id: str = "default",
        stripe_customer_id: str | None = None,
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE users
                SET tier = ?, stripe_customer_id = COALESCE(?, stripe_customer_id)
                WHERE id = ? AND tenant_id = ?
                """,
                (tier, stripe_customer_id, user_id, tenant_id),
            )

    def get_usage_status(self, subject_key: str, tier: UsageTierType) -> UsageStatus:
        limit = _daily_limit_for_tier(tier)
        day = _utc_day()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT count FROM ai_usage WHERE subject_key = ? AND day_utc = ?",
                (subject_key, day),
            ).fetchone()
            used = int(row["count"]) if row is not None else 0
        return UsageStatus(
            tier=tier,
            used_today=used,
            daily_limit=limit,
            remaining=max(0, limit - used),
        )

    def consume_ai_quota(
        self, subject_key: str, tier: UsageTierType
    ) -> tuple[bool, UsageStatus]:
        limit = _daily_limit_for_tier(tier)
        day = _utc_day()
        with self._lock, self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT count FROM ai_usage WHERE subject_key = ? AND day_utc = ?",
                (subject_key, day),
            ).fetchone()
            used = int(row["count"]) if row is not None else 0
            if used >= limit:
                conn.execute("COMMIT")
                return False, UsageStatus(
                    tier=tier, used_today=used, daily_limit=limit, remaining=0
                )
            new_used = used + 1
            conn.execute(
                """
                INSERT INTO ai_usage (subject_key, day_utc, count)
                VALUES (?, ?, ?)
                ON CONFLICT(subject_key, day_utc) DO UPDATE SET count = excluded.count
                """,
                (subject_key, day, new_used),
            )
            conn.execute("COMMIT")
        return True, UsageStatus(
            tier=tier,
            used_today=new_used,
            daily_limit=limit,
            remaining=max(0, limit - new_used),
        )

    def list_saved_charts(
        self, user_id: str, tenant_id: str = "default"
    ) -> list[SavedChartRecord]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, label, birth_json, created_at
                FROM saved_charts
                WHERE tenant_id = ? AND user_id = ?
                ORDER BY created_at DESC
                """,
                (tenant_id, user_id),
            ).fetchall()
        out: list[SavedChartRecord] = []
        for row in rows:
            try:
                birth_data = json.loads(str(row["birth_json"]))
            except Exception:
                continue
            if isinstance(birth_data, dict):
                out.append(
                    SavedChartRecord(
                        id=str(row["id"]),
                        label=str(row["label"]),
                        birth=birth_data,
                        created_at=str(row["created_at"]),
                    )
                )
        return out

    def save_chart(
        self,
        user_id: str,
        label: str,
        birth: dict[str, Any],
        tenant_id: str = "default",
    ) -> SavedChartRecord:
        clean_label = label.strip()[:80] or "Saved Chart"
        cid = str(uuid.uuid4())
        now_iso = datetime.now(timezone.utc).isoformat()
        birth_json = json.dumps(birth, sort_keys=True)
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO saved_charts (id, tenant_id, user_id, label, birth_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (cid, tenant_id, user_id, clean_label, birth_json, now_iso),
            )
        return SavedChartRecord(
            id=cid, label=clean_label, birth=dict(birth), created_at=now_iso
        )

    def delete_chart(
        self, user_id: str, chart_id: str, tenant_id: str = "default"
    ) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM saved_charts WHERE id = ? AND user_id = ? AND tenant_id = ?",
                (chart_id, user_id, tenant_id),
            )
            return cur.rowcount > 0


default_auth_store = AuthStore()
