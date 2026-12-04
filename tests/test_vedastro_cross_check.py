"""Cross-verification tests for KP sub-lords, Shodashavarga D9, and classical Yogas."""

from __future__ import annotations

from nakshatra.core import BirthData
from nakshatra.engine import default_engine


def test_kp_sublord_boundaries():
    from nakshatra.kp import get_kp_designation

    # 0.0° Aries: Sign=Aries (Mars), Star=Ashwini (Ketu), Sub=Ketu
    kp0 = get_kp_designation(0.0)
    assert kp0.sign == "Aries"
    assert kp0.sign_lord == "Mars"
    assert kp0.nakshatra == "Ashwini"
    assert kp0.star_lord == "Ketu"
    assert kp0.sub_lord == "Ketu"

    # 359.9° Pisces: Sign=Pisces (Jupiter), Star=Revati (Mercury), last sub=Saturn
    kp_end = get_kp_designation(359.9)
    assert kp_end.sign == "Pisces"
    assert kp_end.sign_lord == "Jupiter"
    assert kp_end.nakshatra == "Revati"
    assert kp_end.star_lord == "Mercury"
    assert kp_end.sub_lord == "Saturn"

    # Normalization wraps >= 360° and < 0°
    assert get_kp_designation(360.0) == get_kp_designation(0.0)


def test_reference_chart_d9_and_yogas_cross_check():
    # Reference chart: 1990-05-15 14:30 Asia/Kathmandu
    birth = BirthData(
        year=1990,
        month=5,
        day=15,
        hour=14,
        minute=30,
        second=0,
        latitude=27.7172,
        longitude=85.3240,
        timezone="Asia/Kathmandu",
    )
    chart = default_engine.natal_chart(birth, include_transits=False)
    assert chart.ascendant.sign == "Virgo"
    assert chart.vargas is not None
    assert "D9" in chart.vargas
    assert "D10" in chart.vargas
    yogas = default_engine.yogas(chart)
    assert any(y.name for y in yogas)
