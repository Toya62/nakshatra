"""Varga invariant tests: Rahu and Ketu must occupy opposite signs across all Vargas."""

from __future__ import annotations

from nakshatra.core import BirthData, calculate_chart


def test_rahu_ketu_opposite_across_all_vargas():
    # Cairo 1984-01-20 07:13 chart where D2 Hora placed Rahu and Ketu in the same sign
    chart = calculate_chart(
        BirthData(
            year=1984,
            month=1,
            day=20,
            hour=7,
            minute=13,
            latitude=30.0444,
            longitude=31.2357,
            timezone="Africa/Cairo",
        )
    )
    assert chart.vargas is not None
    for varga, pos in chart.vargas.items():
        rahu = pos.get("North Node") or pos.get("Rahu")
        ketu = pos.get("South Node") or pos.get("Ketu")
        assert rahu and ketu, f"Missing nodes in {varga}"
        assert rahu != ketu, f"Nodes collided in same sign {rahu} in {varga}"
