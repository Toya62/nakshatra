"""Tests for the ChartPromptContract deep module (nakshatra/ai/chart_context.py)."""

from __future__ import annotations

from nakshatra.ai.chart_context import compact_birth_context, format_chart_contract
from nakshatra.core import BirthData, calculate_chart


def _sample_chart_dict() -> dict:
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
    d = chart.model_dump()
    # Add 7 synthetic yogas to prove full list is NOT capped at 5
    d["yogas"] = [
        {"name": f"TestYoga{i}", "category": "Raja", "strength": "Strong"}
        for i in range(1, 8)
    ]
    return d


def test_format_chart_contract_includes_phase2_depth():
    chart_dict = _sample_chart_dict()
    summary = format_chart_contract(chart_dict, include_muhurtha=False)

    # D9 Navamsha + key Vargas
    assert "Navamsha (D9)" in summary
    assert "Dashamsha (D10)" in summary
    # Shadbala per planet
    assert "Shadbala" in summary
    # Bhinnashtakavarga (BAV) + Sarvashtakavarga (SAV)
    assert "Sarvashtakavarga" in summary
    assert "Bhinnashtakavarga" in summary
    # Full Yoga list (not capped at 5)
    assert "TestYoga6" in summary
    assert "TestYoga7" in summary
    # Full Mahadasha timeline
    assert "Full Mahadasha Timeline" in summary
    # Compactness guard (< 3500 rough tokens ~ 14,000 chars)
    assert len(summary) < 14000


def test_compact_birth_context_preserves_current_dasha_and_prunes_bloat():
    chart_dict = _sample_chart_dict()
    compact = compact_birth_context(chart_dict)
    assert "vargas" not in compact
    assert "shadbala" not in compact
    assert "current_dasha" in compact
    assert "planets" in compact
