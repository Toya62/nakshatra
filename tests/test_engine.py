"""Tests for the deep JyotishEngine facade shared by FastAPI and MCP."""

from __future__ import annotations

from datetime import datetime

from nakshatra.core import Ayanamsa, BirthData, HouseSystem, calculate_chart


def _sample_birth() -> BirthData:
    return BirthData(
        year=1990,
        month=5,
        day=15,
        hour=14,
        minute=30,
        second=0,
        latitude=27.7172,
        longitude=85.3240,
        timezone="Asia/Kathmandu",
        place_name="Kathmandu",
    )


def test_engine_natal_chart_matches_core_defaults():
    from nakshatra.engine import JyotishEngine, default_engine

    birth = _sample_birth()
    assert default_engine.default_ayanamsa == Ayanamsa.JHORA_LAHIRI
    assert default_engine.default_house_system == HouseSystem.WHOLE_SIGN

    chart = default_engine.natal_chart(birth, include_transits=False)
    direct = calculate_chart(birth, include_transits=False)
    assert chart.ascendant.sign == direct.ascendant.sign
    assert round(chart.ascendant.degree_in_sign, 6) == round(direct.ascendant.degree_in_sign, 6)
    assert len(chart.planets) == len(direct.planets)


def test_engine_panchanga_compatibility_transits_muhurtha_yogas():
    from nakshatra.engine import default_engine

    birth = _sample_birth()
    dt = datetime(2026, 12, 4, 12, 0)
    panchanga = default_engine.panchanga(dt, 27.7172, 85.3240, "Asia/Kathmandu")
    assert panchanga.tithi is not None

    muhurtha = default_engine.muhurtha(dt, 27.7172, 85.3240, "Asia/Kathmandu")
    assert muhurtha.rahu_kalam is not None

    chart = default_engine.natal_chart(birth, include_transits=False)
    yogas = default_engine.yogas(chart)
    assert isinstance(yogas, list)

    transits = default_engine.transits(chart, transit_date=dt)
    assert transits is not None

    compat = default_engine.compatibility(birth, birth)
    assert compat.overall_score == 36.0
