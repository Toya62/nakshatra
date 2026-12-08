"""Proactive Jyotish engine helpers (Phase 7): alerts, remedy planner, muhurtha finder, compatibility explainer.

Explanation policy (S7 decision, recorded here so the next review does not
re-flag it): the LLM writes the explanation when a provider is available
(the API layer passes ``llm_explanation`` in); otherwise a deterministic
template is used. Every response reports ``explanation_source`` ("llm" or
"template"), so the UI never presents a template as an AI explanation.
All dates and scores always come from the engine, never from the LLM.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from nakshatra.compatibility import CompatibilityReport
from nakshatra.core import BirthData, ChartData
from nakshatra.muhurtha import calculate_muhurtha
from nakshatra.remedies import RemediesReport
from nakshatra.transits import TransitReport

# ---------------------------------------------------------------------------
# Alert snapshots: baseline per (session_id, chart_hash), persisted to disk
# so change detection survives a server restart (M9). In-memory cache is
# the source of truth at runtime; the file is a durable backup. All file
# IO is defensive: a missing or unwritable file degrades to memory-only.
# ---------------------------------------------------------------------------

_SNAPSHOT_ENV_VAR = "NAKSHATRA_ALERT_SNAPSHOTS"
_DEFAULT_SNAPSHOT_PATH = "data/alert_snapshots.json"

_LAST_ALERT_SNAPSHOT: dict[tuple[str, str], dict[str, Any]] = {}
_SNAPSHOTS_LOADED = False


def _snapshot_path() -> Path:
    return Path(os.environ.get(_SNAPSHOT_ENV_VAR, _DEFAULT_SNAPSHOT_PATH))


def _load_snapshots() -> None:
    global _SNAPSHOTS_LOADED
    if _SNAPSHOTS_LOADED:
        return
    _SNAPSHOTS_LOADED = True
    try:
        raw = json.loads(_snapshot_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if isinstance(raw, dict):
        for key, snap in raw.items():
            try:
                session_id, chart_hash = key.split("|", 1)
            except ValueError:
                continue
            if isinstance(snap, dict):
                _LAST_ALERT_SNAPSHOT[(session_id, chart_hash)] = snap


def _save_snapshots() -> None:
    try:
        path = _snapshot_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {f"{sid}|{ch}": snap for (sid, ch), snap in _LAST_ALERT_SNAPSHOT.items()}
        path.write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
    except OSError:
        pass


def acknowledge_alerts(
    session_id: str | None,
    chart_hash: str,
    snapshot: dict[str, Any],
    tenant_id: str = "default",
) -> bool:
    """Mark the given snapshot as seen: future checks compare against it."""
    if not session_id or not isinstance(snapshot, dict):
        return False
    _load_snapshots()
    scoped_sid = f"{tenant_id}:{session_id}"
    _LAST_ALERT_SNAPSHOT[(scoped_sid, chart_hash)] = {
        k: snapshot.get(k)
        for k in ("md_lord", "ad_lord", "saturn_sign", "sade_sati_active")
    }
    _save_snapshots()
    return True


def build_proactive_alerts(
    chart: ChartData,
    transits: TransitReport,
    session_id: str | None = None,
    chart_hash: str = "default",
    tenant_id: str = "default",
) -> dict[str, Any]:
    """Generate deterministic dasha and transit alerts without LLM date invention.

    Change alerts compare the current state against the stored baseline for
    (session_id, chart_hash). The baseline is created on the first check
    (no change alerts then, only a current-state card) and is updated only
    when the user acknowledges (POST /ai/alerts/acknowledge), so a missed
    change alert keeps re-surfacing until it is seen. Without a session id
    there is no baseline to compare against, so only the this-week and
    current-state cards are returned.
    """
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
    _load_snapshots()
    key = (f"{tenant_id}:{session_id}" if session_id else f"{tenant_id}:anon", chart_hash)
    prev = _LAST_ALERT_SNAPSHOT.get(key) if session_id else None
    baseline_known = prev is not None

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
    elif session_id:
        # First check for this session/chart: store the baseline, do not
        # claim any change (there is nothing to compare against yet).
        _LAST_ALERT_SNAPSHOT[key] = snapshot
        _save_snapshots()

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

    if not baseline_known:
        # No previous state to compare against (first check, or no session
        # id): say so plainly instead of silently skipping change detection.
        alerts.append(
            {
                "kind": "current_state",
                "title": "Current state recorded",
                "detail": (
                    "This is the first check for this chart, so there is no previous "
                    "state to compare against. Change alerts will appear here from "
                    "the next check onward."
                    if session_id
                    else "No session is active, so changes cannot be tracked. Open a consultation to start tracking."
                ),
            }
        )

    return {
        "snapshot": snapshot,
        "baseline_known": baseline_known,
        "alerts": alerts,
    }


# ---------------------------------------------------------------------------
# Remedy planner (M6): dated steps, saved per session, LLM explanation.
# ---------------------------------------------------------------------------

_REMEDY_PLANS: dict[tuple[str, str], dict[str, Any]] = {}


def save_remedy_plan(
    session_id: str | None,
    chart_hash: str,
    plan: dict[str, Any],
    tenant_id: str = "default",
) -> None:
    """Persist a generated remedy plan for (tenant_id, session_id, chart_hash)."""
    if session_id:
        _REMEDY_PLANS[(f"{tenant_id}:{session_id}", chart_hash)] = plan


def get_remedy_plan(
    session_id: str | None,
    chart_hash: str,
    tenant_id: str = "default",
) -> dict[str, Any] | None:
    """Return the saved remedy plan for (tenant_id, session_id, chart_hash), if any."""
    if not session_id:
        return None
    return _REMEDY_PLANS.get((f"{tenant_id}:{session_id}", chart_hash))


def build_remedy_plan(
    chart: ChartData,
    remedies: RemediesReport,
    reference_date: datetime | None = None,
    timezone: str = "UTC",
    llm_explanation: str | None = None,
) -> dict[str, Any]:
    """Turn deterministic RemediesReport into a dated, step-by-step plan.

    ``start_date`` is the current date in the native's timezone (or the
    given reference date), never naive server-local time. The plan runs
    43 days or until the current Antardasha ends, whichever is earlier,
    and ``duration_days`` is computed from the actual start/end dates.
    """
    cur_md = chart.dashas.current_md if chart.dashas else None
    cur_ad = chart.dashas.current_ad if chart.dashas else None
    try:
        tz = ZoneInfo(timezone or "UTC")
    except Exception:
        tz = ZoneInfo("UTC")
    start_dt = reference_date or datetime.now(tz)
    if start_dt.tzinfo is None:
        start_dt = start_dt.replace(tzinfo=tz)
    start_dt = start_dt.astimezone(tz)
    start_str = start_dt.strftime("%Y-%m-%d")
    ad_end_str = cur_ad.end[:10] if cur_ad else (start_dt + timedelta(days=43)).strftime("%Y-%m-%d")
    plan_end_dt = start_dt + timedelta(days=42)
    plan_end_str = min(plan_end_dt.strftime("%Y-%m-%d"), ad_end_str)
    duration_days = (
        datetime.strptime(plan_end_str, "%Y-%m-%d") - datetime.strptime(start_str, "%Y-%m-%d")
    ).days + 1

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
                "duration_days": duration_days,
                "start_date": start_str,
                "end_date": plan_end_str,
                "dasha_window_end": ad_end_str,
            }
        )

    if llm_explanation:
        explanation = llm_explanation
        explanation_source = "llm"
    elif steps:
        planets = ", ".join(s["planet"] for s in steps)
        explanation = (
            f"For {start_str} to {plan_end_str} ({duration_days} days), work daily on "
            f"{planets}. Each remedy is done between sunrise and sunset; the plan "
            f"ends when the current Antardasha ends ({ad_end_str}) if that is sooner."
        )
        explanation_source = "template"
    else:
        explanation = (
            "No afflicted planets were found for this chart, so no dated remedy "
            "plan is needed right now."
        )
        explanation_source = "template"

    return {
        "active_dasha": (
            f"{cur_md.lord} / {cur_ad.lord}"
            if cur_md and cur_ad
            else ""
        ),
        "start_date": start_str,
        "end_date": plan_end_str,
        "duration_days": duration_days,
        "steps": steps,
        "explanation": explanation,
        "explanation_source": explanation_source,
        "message": (
            ""
            if steps
            else "No afflicted planets found for this chart; no remedies needed right now."
        ),
    }


# ---------------------------------------------------------------------------
# Muhurtha finder (M7): multiple windows per day, Tara Bala, event-type
# scoring, LLM trade-off explanation.
# ---------------------------------------------------------------------------

_NAKSHATRA_ORDER = [
    "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
    "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni",
    "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha",
    "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana",
    "Dhanishta", "Shatabhisha", "Purva Bhadrapada", "Uttara Bhadrapada",
    "Revati",
]

# Tara Bala: position of the day's nakshatra counted from the Janma
# (Moon) nakshatra, reduced mod 9. Favourable: Sampat(2), Kshema(4),
# Sadhaka(6), Mitra(8), Adhi-Mitra(9). Unfavourable: Janma(1), Vipat(3),
# Pratyak(5), Vadha(7).
_TARA_NAMES = {
    1: "Janma", 2: "Sampat", 3: "Vipat", 4: "Kshema", 5: "Pratyak",
    6: "Sadhaka", 7: "Vadha", 8: "Mitra", 9: "Adhi-Mitra",
}
_FAVOURABLE_TARAS = {2, 4, 6, 8, 9}

# Event type -> MuhurthaSuitability attribute. The engine already judges
# each activity; the finder only weights that judgement into the score.
_EVENT_SUITABILITY: dict[str, str] = {
    "marriage": "marriage",
    "wedding": "marriage",
    "business": "business_contract",
    "contract": "business_contract",
    "startup": "business_contract",
    "finance": "financial_investment",
    "investment": "financial_investment",
    "money": "financial_investment",
    "travel": "travel",
    "trip": "travel",
    "journey": "travel",
    "property": "property_purchase",
    "house": "property_purchase",
    "medical": "medical_treatment",
    "health": "medical_treatment",
    "treatment": "medical_treatment",
}

# Hours (local) sampled per day: morning, midday, late afternoon. One
# 09:00 sample per day cannot rank windows within a day.
_WINDOW_HOURS = (7, 12, 17)


def _tara_bala(day_nakshatra: str | None, moon_nakshatra: str | None) -> dict[str, Any]:
    """Tara Bala of the day's nakshatra counted from the Janma nakshatra."""
    if not day_nakshatra or not moon_nakshatra:
        return {"tara": None, "name": "Unknown", "favourable": None, "adjustment": 0}
    if day_nakshatra not in _NAKSHATRA_ORDER or moon_nakshatra not in _NAKSHATRA_ORDER:
        return {"tara": None, "name": "Unknown", "favourable": None, "adjustment": 0}
    position = (_NAKSHATRA_ORDER.index(day_nakshatra) - _NAKSHATRA_ORDER.index(moon_nakshatra)) % 27 + 1
    tara = (position - 1) % 9 + 1
    favourable = tara in _FAVOURABLE_TARAS
    return {
        "tara": tara,
        "name": _TARA_NAMES[tara],
        "favourable": favourable,
        "adjustment": 10 if favourable else -15,
    }


def _event_suitability(event_type: str, rep: Any) -> tuple[bool | None, int]:
    """Whether the engine judges this window suitable for the event type."""
    et = (event_type or "").lower()
    attr = next((a for k, a in _EVENT_SUITABILITY.items() if k in et), None)
    if attr is None:
        return None, 0
    suitable = bool(getattr(rep.suitability, attr, False))
    return suitable, 10 if suitable else -10


def find_best_muhurthas(
    event_type: str,
    start_date: str,
    days: int,
    birth: BirthData,
    moon_nakshatra: str | None = None,
    llm_explanation: str | None = None,
) -> dict[str, Any]:
    """Score candidate windows with the deterministic Muhurtha engine and explain top 3.

    Candidates are real windows (several sampled hours per day), scored by
    the engine and then adjusted by Tara Bala (from the native's Moon
    nakshatra) and by the engine's own suitability judgement for the event
    type. ``llm_explanation`` (from the API layer) explains the top 3 with
    trade-offs; otherwise a deterministic comparison is returned.
    """
    tz_name = birth.timezone or "UTC"
    tz = ZoneInfo(tz_name)
    base_dt = datetime.strptime(start_date, "%Y-%m-%d").replace(tzinfo=tz)
    candidates: list[dict[str, Any]] = []

    for offset in range(max(1, min(days, 30))):
        for hour in _WINDOW_HOURS:
            dt = base_dt + timedelta(days=offset, hours=hour)
            rep = calculate_muhurtha(dt, birth.latitude, birth.longitude, tz_name)
            day_nak = rep.panchanga.nakshatra.name if rep.panchanga and rep.panchanga.nakshatra else None
            tara = _tara_bala(day_nak, moon_nakshatra)
            suitable, event_adj = _event_suitability(event_type, rep)
            score = max(5, min(100, rep.muhurtha_score + tara["adjustment"] + event_adj))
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
                f"For {event_type}, {dt.strftime('%Y-%m-%d %H:%M')} scores {score}/100 "
                f"(engine {rep.muhurtha_score}, Tara Bala {tara['name']} "
                f"{tara['adjustment']:+d}, event suitability {event_adj:+d}; {rep.verdict}). "
                f"Abhijit window: {abhijit}. Avoid Rahu Kalam ({rahu})."
            )
            candidates.append(
                {
                    "date": dt.strftime("%Y-%m-%d"),
                    "time": dt.strftime("%H:%M"),
                    "score": score,
                    "base_score": rep.muhurtha_score,
                    "verdict": rep.verdict,
                    "tara_bala": tara["name"],
                    "tara_favourable": tara["favourable"],
                    "event_suitable": suitable,
                    "abhijit_window": abhijit,
                    "rahu_kalam": rahu,
                    "explanation": explanation,
                }
            )

    ranked = sorted(candidates, key=lambda c: c["score"], reverse=True)[:3]
    if llm_explanation:
        trade_off = llm_explanation
        trade_off_source = "llm"
    elif ranked:
        best = ranked[0]
        parts = [
            f"Best window: {best['date']} {best['time']} ({best['score']}/100, {best['verdict']}, "
            f"Tara Bala {best['tara_bala']})."
        ]
        if len(ranked) > 1:
            second = ranked[1]
            parts.append(
                f"Second: {second['date']} {second['time']} ({second['score']}/100) trades "
                f"{best['score'] - second['score']} points for a different day and Tara Bala "
                f"{second['tara_bala']}."
            )
        if len(ranked) > 2:
            third = ranked[2]
            parts.append(
                f"Third: {third['date']} {third['time']} ({third['score']}/100, Tara Bala "
                f"{third['tara_bala']}) is the fallback if the first two do not work."
            )
        trade_off = " ".join(parts)
        trade_off_source = "template"
    else:
        trade_off = "No windows could be evaluated for this range."
        trade_off_source = "template"

    return {
        "event_type": event_type,
        "start_date": start_date,
        "days_evaluated": max(1, min(days, 30)),
        "windows_evaluated": len(candidates),
        "top_windows": ranked,
        "trade_off_explanation": trade_off,
        "explanation_source": trade_off_source,
    }


def explain_compatibility(
    report: CompatibilityReport,
    llm_explanation: str | None = None,
) -> dict[str, Any]:
    """Explain an Ashtakoota + Kuja Dosha compatibility report in plain English.

    A koota counts as matched only when the engine flags it favourable
    (``is_favorable``); a 50%-of-max score without the engine flag does not
    count, so the explanation can never contradict the engine.
    """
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
    matched = [k for k in kutas if k.is_favorable]
    mismatched = [k for k in kutas if k not in matched]

    matched_summary = [
        f"{k.name} ({k.obtained_score}/{k.max_score}): favourable ({k.bride_val} and {k.groom_val})."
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
        "ai_explanation": llm_explanation or overall,
        "explanation_source": "llm" if llm_explanation else "template",
    }
