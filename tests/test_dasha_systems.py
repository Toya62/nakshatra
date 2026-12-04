"""Tests for Yogini and Tribhagi Dasha systems."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from nakshatra.api import app
from nakshatra.dasha_systems import calculate_tribhagi_dasha, calculate_yogini_dasha


def test_yogini_dasha_ashwini_starts_bhramari():
    # Moon at 0.0 deg = start of Ashwini (nak_idx=0 -> Bhramari, 4 years)
    birth = datetime(1995, 5, 15, 10, 30, 0, tzinfo=timezone.utc)
    res = calculate_yogini_dasha(moon_lon=0.0, birth_dt=birth, cycles=2)
    assert res["system"] == "Yogini"
    assert res["total_cycle_years"] == 36
    maha = res["mahadashas"]
    assert len(maha) == 16  # 8 * 2 cycles
    assert maha[0]["yogini"] == "Bhramari"
    assert maha[0]["lord"] == "Mars"
    assert abs(maha[0]["duration_years"] - 4.0) < 0.01
    # Next is Bhadrika (Mercury, 5 years)
    assert maha[1]["yogini"] == "Bhadrika"
    assert maha[1]["lord"] == "Mercury"
    # Antardashas of first mahadasha sum to 8 and start with Bhramari
    assert len(maha[0]["subs"]) == 8
    assert maha[0]["subs"][0]["yogini"] == "Bhramari"


def test_yogini_dasha_balance_at_midpoint():
    # Moon halfway through Ardra (nak_idx=5, 66.6667..80.0 deg -> Mangala 1 year)
    nak_span = 360.0 / 27.0
    moon_lon = 5.5 * nak_span
    birth = datetime(2000, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    res = calculate_yogini_dasha(moon_lon=moon_lon, birth_dt=birth, cycles=1)
    first = res["mahadashas"][0]
    assert first["yogini"] == "Mangala"
    assert abs(first["duration_years"] - 0.5) < 0.02


def test_tribhagi_dasha_balanced_and_unbalanced():
    birth = datetime(1995, 5, 15, 10, 30, 0, tzinfo=timezone.utc)
    bal = calculate_tribhagi_dasha(moon_lon=0.0, birth_dt=birth, mode="balanced")
    assert bal["system"] == "Tribhagi"
    assert bal["mode"] == "balanced"
    assert abs(bal["total_cycle_years"] - 80.0) < 0.01
    assert bal["mahadashas"][0]["lord"] == "Ketu"
    assert abs(bal["mahadashas"][0]["duration_years"] - (7.0 * 2.0 / 3.0)) < 0.02

    unbal = calculate_tribhagi_dasha(moon_lon=0.0, birth_dt=birth, mode="unbalanced")
    assert unbal["mode"] == "unbalanced"
    assert abs(unbal["total_cycle_years"] - 40.0) < 0.01
    assert abs(unbal["mahadashas"][0]["duration_years"] - (7.0 / 3.0)) < 0.02


def test_extended_dashas_endpoint():
    client = TestClient(app)
    resp = client.post(
        "/dashas/extended",
        json={
            "year": 1995,
            "month": 5,
            "day": 15,
            "hour": 10,
            "minute": 30,
            "second": 0,
            "latitude": 27.7172,
            "longitude": 85.3240,
            "timezone": "Asia/Kathmandu",
        },
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert "yogini" in data
    assert "tribhagi_balanced" in data
    assert "tribhagi_unbalanced" in data
    assert len(data["yogini"]["mahadashas"]) >= 8
