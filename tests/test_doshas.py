"""Tests for unified Dosha Analyzer (Mangalik, Sade Sati/Dhaiya, Kalsarpa)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from nakshatra.api import app
from nakshatra.core import BirthData, calculate_chart
from nakshatra.doshas import analyze_all_doshas, evaluate_shani_dosha


def test_evaluate_shani_dosha_phases():
    # Aries Moon with Saturn in Pisces (12th) -> Sade Sati Rising
    res_rising = evaluate_shani_dosha("Aries", "Pisces")
    assert res_rising["sade_sati_active"] is True
    assert "Rising" in res_rising["phase"]
    assert res_rising["dhaiya_active"] is False

    # Aries Moon with Saturn in Cancer (4th) -> Kantaka Shani / Dhaiya
    res_dhaiya = evaluate_shani_dosha("Aries", "Cancer")
    assert res_dhaiya["sade_sati_active"] is False
    assert res_dhaiya["dhaiya_active"] is True
    assert "4th" in res_dhaiya["phase"]

    # Aries Moon with Saturn in Gemini (3rd) -> Clear
    res_clear = evaluate_shani_dosha("Aries", "Gemini")
    assert res_clear["sade_sati_active"] is False
    assert res_clear["dhaiya_active"] is False


def test_analyze_all_doshas_returns_three_sections():
    birth = BirthData(
        year=1995,
        month=5,
        day=15,
        hour=10,
        minute=30,
        second=0,
        latitude=27.7172,
        longitude=85.3240,
        timezone="Asia/Kathmandu",
    )
    chart = calculate_chart(birth)
    report = analyze_all_doshas(chart, saturn_sign="Pisces")
    assert "mangalik" in report
    assert "sade_sati" in report
    assert "kalsarp" in report
    assert "is_manglik" in report["mangalik"]
    assert "sade_sati_active" in report["sade_sati"]
    assert "has_kalsarp" in report["kalsarp"]


def test_doshas_endpoint():
    client = TestClient(app)
    resp = client.post(
        "/doshas",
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
    assert "mangalik" in data
    assert "sade_sati" in data
    assert "kalsarp" in data
