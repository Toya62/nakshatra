"""
Unit tests for Nakshatra Gochar Transits Engine.
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from nakshatra.core import BirthData, calculate_chart
from nakshatra.transits import (
    FAVORABLE_GOCHAR_HOUSES,
    VEDIC_ASPECTS,
    calculate_transits,
)


def _sample_chart():
    birth = BirthData(
        year=2000,
        month=1,
        day=1,
        hour=12,
        minute=0,
        latitude=23.1765,
        longitude=75.7885,
        timezone="Asia/Kolkata",
    )
    return calculate_chart(birth)


def test_transit_constants():
    """Verify classical Gochar rules and Vedic aspects are well formed."""
    assert 3 in FAVORABLE_GOCHAR_HOUSES["Sun"]
    assert 11 in FAVORABLE_GOCHAR_HOUSES["Saturn"]
    assert 7 in VEDIC_ASPECTS["Jupiter"]
    assert 5 in VEDIC_ASPECTS["Jupiter"]
    assert 9 in VEDIC_ASPECTS["Jupiter"]


def test_calculate_transits():
    """Verify transit calculation overlays properly on a natal chart."""
    chart = _sample_chart()
    t_dt = datetime(2026, 10, 18, 12, 0, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
    report = calculate_transits(chart, transit_date=t_dt)

    assert report.natal_lagna_sign == chart.ascendant.sign
    assert len(report.planets) >= 9
    planet_names = {t.name for t in report.planets}
    assert "Sun" in planet_names
    assert "Saturn" in planet_names
    assert "Jupiter" in planet_names

    # Check that houses are valid 1-12
    for t in report.planets:
        assert 1 <= t.house_from_lagna <= 12
        assert 1 <= t.house_from_moon <= 12
        assert t.sign in [
            "Aries",
            "Taurus",
            "Gemini",
            "Cancer",
            "Leo",
            "Virgo",
            "Libra",
            "Scorpio",
            "Sagittarius",
            "Capricorn",
            "Aquarius",
            "Pisces",
        ]


def test_sade_sati_detection():
    """Verify Sade Sati analysis returns structured data."""
    chart = _sample_chart()
    report = calculate_transits(chart)
    assert report.sade_sati is not None
    assert hasattr(report.sade_sati, "is_active")
    assert hasattr(report.sade_sati, "phase")


def test_unified_sade_sati_and_double_transit():
    """F1/F2: Sade Sati and Double Transit share one canonical definition."""
    from datetime import datetime, timezone

    from nakshatra.doshas import evaluate_shani_dosha
    from nakshatra.rashi_fal import calculate_rashi_fal
    from nakshatra.transits import compute_double_transit_houses, evaluate_sade_sati_state

    active, phase, house = evaluate_sade_sati_state("Capricorn", "Capricorn")
    assert active is True
    assert house == 1
    assert phase == "Peak / Janma Shani (1st from Moon)"
    assert evaluate_shani_dosha("Capricorn", "Capricorn")["phase"] == phase

    # Saturn in Pisces (11), Jupiter in Cancer (3) -> Saturn aspects {11, 1, 5, 8},
    # Jupiter aspects {3, 7, 9, 11}; intersection is Pisces (idx 11), house 3 from Capricorn (idx 9).
    assert compute_double_transit_houses(11, 3, 9) == [3]

    # Rashi Fal uses the same aspect-based Double Transit rule from Moon.
    rf = calculate_rashi_fal(
        BirthData(
            year=1984, month=2, day=17, hour=9, minute=31,
            latitude=27.7172, longitude=85.3240, timezone="Asia/Kathmandu",
        ),
        period="daily",
        reference_date=datetime(2026, 11, 22, 12, 0, tzinfo=timezone.utc),
    )
    assert isinstance(rf.double_transit_houses, list)


def test_varshaphal_punya_and_dhana_saham_distinct():
    """F3: Punya Saham and Dhana Saham must use distinct formulas."""
    from nakshatra.varshaphal import calculate_varshaphal

    report = calculate_varshaphal(_sample_chart().birth_data, target_year=2026)
    by_name = {s.name: s for s in report.sahams}
    assert "Punya Saham" in by_name
    assert "Dhana Saham" in by_name
    assert by_name["Punya Saham"].formula != by_name["Dhana Saham"].formula
    assert by_name["Punya Saham"].longitude != by_name["Dhana Saham"].longitude


def test_kp_section_metadata_and_cusp_sub_lords():
    """F4: KP section includes explicit system metadata and cusp_sub_lords."""
    chart = _sample_chart()
    assert chart.kp is not None
    assert chart.kp["house_system"] == "Placidus"
    assert chart.kp["ayanamsa"] == chart.ayanamsa.value
    assert len(chart.kp["cusp_sub_lords"]) == 12
