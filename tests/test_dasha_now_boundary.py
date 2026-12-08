"""Tests for half-open [start, end) Dasha 'now' boundary consistency."""

from __future__ import annotations

from nakshatra.dasha_systems import _find_active


def test_dasha_boundary_matches_exactly_one_period():
    periods = [
        {"lord": "Venus", "start": "2026-08-28 00:00:00", "end": "2026-12-07 00:00:00"},
        {"lord": "Sun", "start": "2026-12-07 00:00:00", "end": "2027-01-07 00:00:00"},
    ]
    assert _find_active(periods, "2026-12-07 00:00:00")["lord"] == "Sun"
    assert _find_active(periods, "2026-12-08 12:00:00")["lord"] == "Sun"
    assert _find_active(periods, "2026-12-06 23:59:59")["lord"] == "Venus"
