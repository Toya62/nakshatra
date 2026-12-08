"""Unified Dosha Analyzer: Mangalik (Kuja), Sade Sati / Dhaiya, and Kalsarpa.

Reuses compatibility.evaluate_chart_kuja_dosha, transits.evaluate_sade_sati_state,
transits.calculate_transits, and ChartData.get_kalsarp without duplicating logic.
"""

from __future__ import annotations

from typing import Any

from nakshatra.compatibility import evaluate_chart_kuja_dosha
from nakshatra.core import ChartData
from nakshatra.transits import calculate_transits, evaluate_sade_sati_state


def evaluate_shani_dosha(moon_sign: str, saturn_sign: str) -> dict[str, Any]:
    """Evaluate Sade Sati (12th/1st/2nd from Moon) and Dhaiya (4th/8th from Moon)."""
    is_sade_sati, phase, house_from_moon = evaluate_sade_sati_state(moon_sign, saturn_sign)

    dhaiya_active = house_from_moon in {4, 8}
    if not is_sade_sati:
        if house_from_moon == 4:
            phase = "Kantaka Shani / Dhaiya (Saturn in 4th from Moon)"
        elif house_from_moon == 8:
            phase = "Ashtama Shani / Dhaiya (Saturn in 8th from Moon)"
        else:
            phase = "Clear (No active Sade Sati or Dhaiya)"

    return {
        "natal_moon_sign": moon_sign,
        "transit_saturn_sign": saturn_sign,
        "sade_sati_active": is_sade_sati,
        "dhaiya_active": dhaiya_active,
        "phase": phase,
        "house_from_moon": house_from_moon,
    }


def analyze_all_doshas(
    chart: ChartData,
    saturn_sign: str | None = None,
) -> dict[str, Any]:
    """Run Mangalik, Sade Sati/Dhaiya, and Kalsarpa analysis for a natal chart."""
    kuja = evaluate_chart_kuja_dosha(chart)
    kalsarp = chart.get_kalsarp()

    moon = next((p for p in chart.planets if p.name == "Moon"), None)
    moon_sign = moon.sign if moon else (chart.ascendant.sign if chart.ascendant else "Aries")

    resolved_saturn_sign = saturn_sign
    if resolved_saturn_sign is None:
        transits = calculate_transits(chart)
        sat_t = next((p for p in transits.planets if p.name == "Saturn"), None)
        resolved_saturn_sign = sat_t.sign if sat_t else "Pisces"

    shani = evaluate_shani_dosha(moon_sign, resolved_saturn_sign)

    return {
        "mangalik": kuja.model_dump(),
        "sade_sati": shani,
        "kalsarp": kalsarp.model_dump(),
    }
