"""In-memory, TTL-bounded, chart-keyed session memory for AI consultations."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from typing import Any


def _safe_coord(value: Any) -> float:
    """Latitude/longitude as float; None or junk becomes 0.0 instead of a 500."""
    try:
        return round(float(value), 4)
    except (TypeError, ValueError):
        return 0.0


def compute_chart_hash(birth_context: dict[str, Any] | None) -> str:
    """Compute a deterministic hash for the native's birth parameters."""
    if not isinstance(birth_context, dict):
        return "no-chart"
    bdata = birth_context.get("birth_data") or birth_context.get("birth") or {}
    if not isinstance(bdata, dict) or not bdata:
        return "no-chart"
    key_fields = {
        "year": bdata.get("year"),
        "month": bdata.get("month"),
        "day": bdata.get("day"),
        "hour": bdata.get("hour"),
        "minute": bdata.get("minute"),
        "second": bdata.get("second", 0),
        "latitude": _safe_coord(bdata.get("latitude", 0.0)),
        "longitude": _safe_coord(bdata.get("longitude", 0.0)),
        "timezone": bdata.get("timezone", ""),
        "ayanamsa": birth_context.get("ayanamsa", bdata.get("ayanamsa", "jhora_lahiri")),
        "house_system": birth_context.get("house_system", bdata.get("house_system", "WholeSign")),
    }
    raw = json.dumps(key_fields, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


class SessionMemoryStore:
    """Session-scoped conversation memory with 24h TTL and chart-change reset."""

    def __init__(
        self,
        ttl_seconds: int = 86400,
        max_exchanges: int = 10,
        max_sessions: int = 1000,
    ) -> None:
        self._ttl_seconds = ttl_seconds
        self._max_messages = max_exchanges * 2
        self._max_sessions = max_sessions
        self._lock = threading.Lock()
        # session_id -> {"chart_hash": str, "expires_at": float, "messages": list[dict[str, str]]}
        self._sessions: dict[str, dict[str, Any]] = {}

    def _prune_expired(self, now: float) -> None:
        expired = [sid for sid, entry in self._sessions.items() if entry["expires_at"] <= now]
        for sid in expired:
            del self._sessions[sid]
        # Bound process memory: a client minting fresh session ids must not
        # grow the store without limit; evict the oldest-expiring sessions.
        while len(self._sessions) > self._max_sessions:
            oldest = min(self._sessions, key=lambda s: self._sessions[s]["expires_at"])
            del self._sessions[oldest]

    def get_merged_history(
        self,
        session_id: str | None,
        chart_hash: str,
        client_history: list[dict[str, Any]] | None = None,
        tenant_id: str = "default",
    ) -> list[dict[str, str]]:
        """Return authoritative history for (tenant_id, session_id, chart_hash), resetting if chart changed."""
        normalized_client = [
            {"role": str(m.get("role", "user")), "content": str(m.get("content", ""))}
            for m in (client_history or [])
            if isinstance(m, dict) and m.get("content")
        ][-self._max_messages :]

        if not session_id:
            return normalized_client

        scoped_key = f"{tenant_id}:{session_id}"
        now = time.time()
        with self._lock:
            self._prune_expired(now)
            entry = self._sessions.get(scoped_key)
            if entry is None:
                # First use of this session: seed the store from the client
                # history so a server restart does not drop older context
                # from the second request on.
                self._sessions[scoped_key] = {
                    "chart_hash": chart_hash,
                    "expires_at": now + self._ttl_seconds,
                    "messages": normalized_client,
                }
                self._prune_expired(now)
                return normalized_client
            if entry["chart_hash"] != chart_hash:
                # Chart changed: reset stored memory for this session.
                del self._sessions[scoped_key]
                return []
            stored: list[dict[str, str]] = list(entry["messages"])
            # Server copy wins when stored and client disagree; if server is empty, seed from client.
            return (stored or normalized_client)[-self._max_messages :]

    def append_turn(
        self,
        session_id: str | None,
        chart_hash: str,
        question: str,
        answer: str,
        tenant_id: str = "default",
    ) -> None:
        """Record a completed user/assistant turn for the tenant-scoped session."""
        if not session_id:
            return
        scoped_key = f"{tenant_id}:{session_id}"
        now = time.time()
        with self._lock:
            self._prune_expired(now)
            entry = self._sessions.get(scoped_key)
            if entry is None or entry["chart_hash"] != chart_hash:
                messages: list[dict[str, str]] = []
            else:
                messages = list(entry["messages"])
            messages.append({"role": "user", "content": question})
            messages.append({"role": "assistant", "content": answer})
            self._sessions[scoped_key] = {
                "chart_hash": chart_hash,
                "expires_at": now + self._ttl_seconds,
                "messages": messages[-self._max_messages :],
            }


default_session_memory = SessionMemoryStore()
