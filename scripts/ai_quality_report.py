#!/usr/bin/env python3
"""Aggregate live AI consultation quality from server logs (M11).

Parses `nakshatra.ai.observability` log lines written by the /rag/ask and
/rag/ask/stream handlers in nakshatra/api.py. Each line carries key=value
fields such as citation_count=, validation_valid=, latency_ms=,
retrieval_chunks= and is_fallback=, and never contains question text or
birth data.

Usage:
    python scripts/ai_quality_report.py <server log file>
    python scripts/ai_quality_report.py - < server.log   # stdin

The script reports only what the log actually contains. If no matching
lines are found it says so instead of inventing numbers.
"""

from __future__ import annotations

import re
import statistics
import sys

FIELD_RE = re.compile(r"(\w+)=([^\s]+)")


def _parse_line(line: str) -> dict | None:
    if "rag_ask" not in line:
        return None
    fields = dict(FIELD_RE.findall(line))
    if "citation_count" not in fields and "latency_ms" not in fields:
        return None
    return fields


def _as_bool(value: str | None) -> bool | None:
    if value is None:
        return None
    return value.lower() in ("true", "1", "yes")


def report(lines: list[str]) -> dict:
    entries = [e for e in (_parse_line(line) for line in lines) if e]
    if not entries:
        return {"sample_count": 0}

    non_fallback = [e for e in entries if not _as_bool(e.get("is_fallback"))]
    with_citations = [e for e in non_fallback if int(e.get("citation_count", "0")) > 0]
    validated = [e for e in non_fallback if _as_bool(e.get("validation_valid")) is not None]
    valid = [e for e in validated if _as_bool(e.get("validation_valid"))]

    latencies = [float(e["latency_ms"]) for e in entries if "latency_ms" in e]
    return {
        "sample_count": len(entries),
        "fallback_rate": (len(entries) - len(non_fallback)) / len(entries),
        "citation_coverage": (len(with_citations) / len(non_fallback)) if non_fallback else 0.0,
        "validation_valid_rate": (len(valid) / len(validated)) if validated else 0.0,
        "validated_sample_count": len(validated),
        "median_latency_ms": statistics.median(latencies) if latencies else None,
        "p95_latency_ms": (
            sorted(latencies)[int(0.95 * len(latencies)) - 1] if latencies else None
        ),
    }


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: python scripts/ai_quality_report.py <server log file | ->", file=sys.stderr)
        return 2
    if sys.argv[1] == "-":
        lines = sys.stdin.read().splitlines()
    else:
        lines = open(sys.argv[1], encoding="utf-8", errors="replace").read().splitlines()
    result = report(lines)
    if result["sample_count"] == 0:
        print("No rag_ask log lines found. Nothing measured.")
        return 0
    print(f"sample_count: {result['sample_count']}")
    print(f"fallback_rate: {result['fallback_rate']:.3f}")
    print(f"citation_coverage (non-fallback answers with >=1 citation): {result['citation_coverage']:.3f}")
    print(
        f"validation_valid_rate: {result['validation_valid_rate']:.3f} "
        f"(over {result['validated_sample_count']} validated answers)"
    )
    if result["median_latency_ms"] is not None:
        print(f"median_latency_ms: {result['median_latency_ms']:.1f}")
    if result["p95_latency_ms"] is not None:
        print(f"p95_latency_ms: {result['p95_latency_ms']:.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
