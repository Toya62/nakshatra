"""Proactive Jyotish engine helpers (Phase 7): alerts, remedy planner, muhurtha finder, compatibility explainer."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from nakshatra.compatibility import CompatibilityReport
from nakshatra.core import BirthData, ChartData
from nakshatra.muhurtha import calculate_muhurtha
from nakshatra.remedies import RemediesReport
from nakshatra.transits import TransitReport

# In-memory previous-check snapshot per (session_id, chart_hash) for dasha/transit change detection.
_LAST_ALERT_SNAPSHOT: dict[tuple[str, str], dict[str, Any]] = {}


def build_proactive_alerts(
    chart: ChartData,
    transits: TransitReport,
    session_id: str | None = None,
    chart_hash: str = "default",
) -> dict[str, Any]:
    """Generate deterministic dasha and transit alerts without LLM date invention."""
    cur_md = chart.dashas.current_md if chart.dashas else None
    cur_ad = chart.dashas.current_ad if chart.dashas else None
    saturn_transit = next((p for p in transits.planets if p.name == "Saturn"), None)
    sade_sati = transits.sade_sati

    snapshot = {
        "md_lord": cur_md.lord if cur_md else "",
        "ad_lord": cur_ad.lord if cur_ad else "",
        "saturn_sign": saturn_transit.sign if saturn_transit else "",
        "sade_sati_active": bool(sade_sati.is_active),
    }

    alerts: list[dict[str, str]] = []
    key = (session_id or "anon", chart_hash)
    prev = _LAST_ALERT_SNAPSHOT.get(key) if session_id else None

    if prev is not None:
        if prev.get("md_lord") != snapshot["md_lord"] and cur_md:
            alerts.append(
                {
                    "kind": "dasha_change",
                    "title": f"New Mahadasha: {cur_md.lord}",
                    "detail": f"{cur_md.lord} Mahadasha runs from {cur_md.start[:10]} to {cur_md.end[:10]}.",
                }
            )
        if prev.get("ad_lord") != snapshot["ad_lord"] and cur_ad:
            alerts.append(
                {
                    "kind": "antardasha_change",
                    "title": f"New Antardasha: {cur_ad.lord}",
                    "detail": f"{cur_ad.lord} Antardasha runs from {cur_ad.start[:10]} to {cur_ad.end[:10]}.",
                }
            )
        if prev.get("saturn_sign") != snapshot["saturn_sign"] and saturn_transit:
            alerts.append(
                {
                    "kind": "saturn_sign_change",
                    "title": f"Saturn entered {saturn_transit.sign}",
                    "detail": f"Saturn is now transiting {saturn_transit.sign} (House {saturn_transit.house_from_lagna} from Lagna).",
                }
            )
        if prev.get("sade_sati_active") != snapshot["sade_sati_active"]:
            state = "started" if sade_sati.is_active else "ended"
            alerts.append(
                {
                    "kind": "sade_sati_change",
                    "title": f"Sade Sati {state}",
                    "detail": f"Sade Sati status: {sade_sati.phase} (Saturn in {sade_sati.saturn_sign}).",
                }
            )

    if session_id:
        _LAST_ALERT_SNAPSHOT[key] = snapshot

    # Always include a concise current-period summary card from engine values.
    if cur_md and cur_ad:
        alerts.append(
            {
                "kind": "this_week",
                "title": f"Active Period: {cur_md.lord} MD / {cur_ad.lord} AD",
                "detail": (
                    f"{cur_md.lord} MD ({cur_md.start[:10]} to {cur_md.end[:10]}), "
                    f"{cur_ad.lord} AD ({cur_ad.start[:10]} to {cur_ad.end[:10]}). "
                    f"Sade Sati: {'Active (' + (sade_sati.phase or '') + ')' if sade_sati.is_active else 'Inactive'}."
                ),
            }
        )

    return {
        "snapshot": snapshot,
        "alerts": alerts,
    }


def build_remedy_plan(
    chart: ChartData,
    remedies: RemediesReport,
    reference_date: datetime | None = None,
) -> dict[str, Any]:
    """Turn deterministic RemediesReport into a dated, step-by-step 43-day plan."""
    cur_md = chart.dashas.current_md if chart.dashas else None
    cur_ad = chart.dashas.current_ad if chart.dashas else None
    start_dt = reference_date or datetime.now()
    start_str = start_dt.strftime("%Y-%m-%d")
    ad_end_str = cur_ad.end[:10] if cur_ad else (start_dt + timedelta(days=43)).strftime("%Y-%m-%d")
    plan_end_dt = start_dt + timedelta(days=42)
    plan_end_str = min(plan_end_dt.strftime("%Y-%m-%d"), ad_end_str)

    steps: list[dict[str, Any]] = []
    for item in remedies.afflicted_planets[:4]:
        lk = item.lal_kitab
        action = (
            lk.symbolic_action
            or lk.household_remedy
            or item.parashari.charity_day
        )
        seva = lk.creature_service or lk.household_remedy
        savdhani = "; ".join(lk.forbidden_actions[:2]) if lk.forbidden_actions else "Maintain clean ethical conduct."
        steps.append(
            {
                "planet": item.planet,
                "house": item.house,
                "severity": item.severity,
                "action": action,
                "seva": seva,
                "savdhani": savdhani,
                "frequency": "Daily between sunrise and sunset",
                "duration_days": 43,
                "start_date": start_str,
                "end_date": plan_end_str,
                "dasha_window_end": ad_end_str,
            }
        )

    return {
        "active_dasha": (
            f"{cur_md.lord} / {cur_ad.lord}"
            if cur_md and cur_ad
            else ""
        ),
        "start_date": start_str,
        "end_date": plan_end_str,
        "steps": steps,
    }


def find_best_muhurthas(
    event_type: str,
    start_date: str,
    days: int,
    birth: BirthData,
) -> dict[str, Any]:
    """Score candidate days with the deterministic Muhurtha engine and explain top 3."""
    tz_name = birth.timezone or "UTC"
    tz = ZoneInfo(tz_name)
    base_dt = datetime.strptime(start_date, "%Y-%m-%d").replace(hour=9, minute=0, tzinfo=tz)
    candidates: list[dict[str, Any]] = []

    for offset in range(max(1, min(days, 30))):
        dt = base_dt + timedelta(days=offset)
        rep = calculate_muhurtha(dt, birth.latitude, birth.longitude, tz_name)
        abhijit = (
            f"{rep.abhijit_muhurtha.start_time} to {rep.abhijit_muhurtha.end_time}"
            if rep.abhijit_muhurtha
            else "Unavailable"
        )
        rahu = (
            f"{rep.rahu_kalam.start_time} to {rep.rahu_kalam.end_time}"
            if rep.rahu_kalam
            else "None"
        )
        explanation = (
            f"For {event_type}, {dt.strftime('%Y-%m-%d')} scores {rep.muhurtha_score}/100 ({rep.verdict}). "
            f"Abhijit window: {abhijit}. Avoid Rahu Kalam ({rahu})."
        )
        candidates.append(
            {
                "date": dt.strftime("%Y-%m-%d"),
                "score": rep.muhurtha_score,
                "verdict": rep.verdict,
                "abhijit_window": abhijit,
                "rahu_kalam": rahu,
                "explanation": explanation,
            }
        )

    ranked = sorted(candidates, key=lambda c: c["score"], reverse=True)[:3]
    return {
        "event_type": event_type,
        "start_date": start_date,
        "days_evaluated": len(candidates),
        "top_windows": ranked,
    }


def explain_compatibility(report: CompatibilityReport) -> dict[str, Any]:
    """Explain an Ashtakoota + Kuja Dosha compatibility report in plain English."""
    ak = report.ashtakoota
    kutas = [
        ak.varna,
        ak.vashya,
        ak.tara,
        ak.yoni,
        ak.graha_maitri,
        ak.gana,
        ak.bhakoot,
        ak.nadi,
    ]
    matched = [k for k in kutas if k.is_favorable or k.obtained_score >= (k.max_score * 0.5)]
    mismatched = [k for k in kutas if k not in matched]

    matched_summary = [
        f"{k.name} ({k.obtained_score}/{k.max_score}): strong alignment ({k.bride_val} and {k.groom_val})."
        for k in matched
    ]
    mismatch_summary = [
        f"{k.name} ({k.obtained_score}/{k.max_score}): difference between {k.bride_val} and {k.groom_val}; {k.notes or 'calls for conscious communication.'}"
        for k in mismatched
    ]

    overall = (
        f"Ashtakoota score is {report.ashtakoota.total_score}/36 ({report.ashtakoota.percentage}%), "
        f"rated {report.ashtakoota.verdict}. "
        f"{len(matched)} of {len(kutas)} kootas align well, while {len(mismatched)} show differences to navigate consciously."
    )
    return {
        "total_score": report.ashtakoota.total_score,
        "max_score": 36,
        "percentage": report.ashtakoota.percentage,
        "verdict": report.ashtakoota.verdict,
        "summary": overall,
        "matched_kootas": matched_summary,
        "mismatched_kootas": mismatch_summary,
    }
