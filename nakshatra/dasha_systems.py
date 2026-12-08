"""Extended Vedic Dasha Systems: Yogini (36y) and Tribhagi (80y/40y).

Deterministic sidereal Moon-nakshatra-based calculations matching classical
Brihat Parashara Hora Shastra and Nepali Panchanga Nirnayak conventions.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Literal

DAYS_PER_YEAR = 365.25
NAKSHATRA_SPAN = 360.0 / 27.0

# 8 Yoginis: (yogini_name, planet_lord, years)
YOGINI_SEQUENCE: tuple[tuple[str, str, int], ...] = (
    ("Mangala", "Moon", 1),
    ("Pingala", "Sun", 2),
    ("Dhanya", "Jupiter", 3),
    ("Bhramari", "Mars", 4),
    ("Bhadrika", "Mercury", 5),
    ("Ulka", "Saturn", 6),
    ("Siddha", "Venus", 7),
    ("Sankata", "Rahu", 8),
)


# 9 Vimshottari lords & base years (scaled 2/3 for balanced Tribhagi, 1/3 for unbalanced)
VIMSHOTTARI_BASE: tuple[tuple[str, int], ...] = (
    ("Ketu", 7),
    ("Venus", 20),
    ("Sun", 6),
    ("Moon", 10),
    ("Mars", 7),
    ("Rahu", 18),
    ("Jupiter", 16),
    ("Saturn", 19),
    ("Mercury", 17),
)


def _fmt_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _nakshatra_progress(moon_lon: float) -> tuple[int, float]:
    """Return (0-based nakshatra index 0..26, remaining fraction 0..1)."""
    lon = moon_lon % 360.0
    nak_idx = int(lon // NAKSHATRA_SPAN) % 27
    elapsed_in_nak = (lon % NAKSHATRA_SPAN) / NAKSHATRA_SPAN
    remaining = max(0.0, min(1.0, 1.0 - elapsed_in_nak))
    return nak_idx, remaining


def _find_active(periods: list[dict[str, Any]], now_str: str) -> dict[str, Any] | None:
    for p in periods:
        if p["start"] <= now_str < p["end"]:
            return p
    return periods[-1] if (periods and now_str >= periods[-1]["end"]) else (periods[0] if periods else None)


def calculate_yogini_dasha(
    moon_lon: float,
    birth_dt: datetime,
    cycles: int = 3,
    reference_dt: datetime | None = None,
) -> dict[str, Any]:
    """Compute Yogini Dasha (36-year cycle, 8 Yoginis + Antardashas)."""
    nak_idx, remaining_frac = _nakshatra_progress(moon_lon)
    # Classical formula: (nak_number + 3) % 8 (1-based) -> 0-based index is (nak_idx + 3) % 8
    start_idx = (nak_idx + 3) % 8

    cursor = birth_dt
    mahadashas: list[dict[str, Any]] = []
    total_periods = max(1, cycles) * 8

    for step in range(total_periods):
        idx = (start_idx + step) % 8
        yogini_name, lord, full_years = YOGINI_SEQUENCE[idx]
        frac = remaining_frac if step == 0 else 1.0
        dur_years = full_years * frac
        end_dt = cursor + timedelta(days=dur_years * DAYS_PER_YEAR)

        # Antardashas proportional within the full or remaining Mahadasha
        subs: list[dict[str, Any]] = []
        sub_cursor = cursor
        for sub_step in range(8):
            sub_idx = (idx + sub_step) % 8
            sub_yogini, sub_lord, sub_years = YOGINI_SEQUENCE[sub_idx]
            sub_dur_years = dur_years * (sub_years / 36.0)
            sub_end = sub_cursor + timedelta(days=sub_dur_years * DAYS_PER_YEAR)

            # Pratyantardashas proportional within the Antardasha
            sub_subs: list[dict[str, Any]] = []
            sub_sub_cursor = sub_cursor
            for sub_sub_step in range(8):
                sub_sub_idx = (sub_idx + sub_sub_step) % 8
                sub_sub_yogini, sub_sub_lord, sub_sub_years = YOGINI_SEQUENCE[sub_sub_idx]
                sub_sub_dur_years = sub_dur_years * (sub_sub_years / 36.0)
                sub_sub_end = sub_sub_cursor + timedelta(days=sub_sub_dur_years * DAYS_PER_YEAR)
                sub_subs.append(
                    {
                        "yogini": sub_sub_yogini,
                        "lord": sub_sub_lord,
                        "start": _fmt_dt(sub_sub_cursor),
                        "end": _fmt_dt(sub_sub_end),
                        "duration_years": round(sub_sub_dur_years, 3),
                        "level": 3,
                    }
                )
                sub_sub_cursor = sub_sub_end

            subs.append(
                {
                    "yogini": sub_yogini,
                    "lord": sub_lord,
                    "start": _fmt_dt(sub_cursor),
                    "end": _fmt_dt(sub_end),
                    "duration_years": round(sub_dur_years, 3),
                    "level": 2,
                    "subs": sub_subs,
                }
            )
            sub_cursor = sub_end

        mahadashas.append(
            {
                "yogini": yogini_name,
                "lord": lord,
                "start": _fmt_dt(cursor),
                "end": _fmt_dt(end_dt),
                "duration_years": round(dur_years, 3),
                "level": 1,
                "subs": subs,
            }
        )
        cursor = end_dt

    now = reference_dt or datetime.now(timezone.utc)
    now_str = _fmt_dt(now)
    current_md = _find_active(mahadashas, now_str)
    current_ad = _find_active(current_md["subs"], now_str) if current_md else None
    current_pd = _find_active(current_ad["subs"], now_str) if current_ad else None

    return {
        "system": "Yogini",
        "total_cycle_years": 36,
        "starting_yogini": YOGINI_SEQUENCE[start_idx][0],
        "current_md": current_md,
        "current_ad": current_ad,
        "current_pd": current_pd,
        "mahadashas": mahadashas,
    }


def calculate_tribhagi_dasha(
    moon_lon: float,
    birth_dt: datetime,
    mode: Literal["balanced", "unbalanced"] = "balanced",
    cycles: int = 2,
    reference_dt: datetime | None = None,
) -> dict[str, Any]:
    """Compute Tribhagi Dasha (80-year balanced = 2/3 Vimshottari, or 40-year unbalanced = 1/3)."""
    nak_idx, remaining_frac = _nakshatra_progress(moon_lon)
    start_idx = nak_idx % 9
    scale = (2.0 / 3.0) if mode == "balanced" else (1.0 / 3.0)
    cycle_years = round(120.0 * scale, 2)

    cursor = birth_dt
    mahadashas: list[dict[str, Any]] = []
    total_periods = max(1, cycles) * 9

    for step in range(total_periods):
        idx = (start_idx + step) % 9
        lord, base_years = VIMSHOTTARI_BASE[idx]
        scaled_years = base_years * scale
        frac = remaining_frac if step == 0 else 1.0
        dur_years = scaled_years * frac
        end_dt = cursor + timedelta(days=dur_years * DAYS_PER_YEAR)

        subs: list[dict[str, Any]] = []
        sub_cursor = cursor
        for sub_step in range(9):
            sub_idx = (idx + sub_step) % 9
            sub_lord, sub_base_years = VIMSHOTTARI_BASE[sub_idx]
            sub_dur_years = dur_years * (sub_base_years / 120.0)
            sub_end = sub_cursor + timedelta(days=sub_dur_years * DAYS_PER_YEAR)

            # Pratyantardashas proportional within the Antardasha
            sub_subs: list[dict[str, Any]] = []
            sub_sub_cursor = sub_cursor
            for sub_sub_step in range(9):
                sub_sub_idx = (sub_idx + sub_sub_step) % 9
                sub_sub_lord, sub_sub_base_years = VIMSHOTTARI_BASE[sub_sub_idx]
                sub_sub_dur_years = sub_dur_years * (sub_sub_base_years / 120.0)
                sub_sub_end = sub_sub_cursor + timedelta(days=sub_sub_dur_years * DAYS_PER_YEAR)
                sub_subs.append(
                    {
                        "lord": sub_sub_lord,
                        "start": _fmt_dt(sub_sub_cursor),
                        "end": _fmt_dt(sub_sub_end),
                        "duration_years": round(sub_sub_dur_years, 3),
                        "level": 3,
                    }
                )
                sub_sub_cursor = sub_sub_end

            subs.append(
                {
                    "lord": sub_lord,
                    "start": _fmt_dt(sub_cursor),
                    "end": _fmt_dt(sub_end),
                    "duration_years": round(sub_dur_years, 3),
                    "level": 2,
                    "subs": sub_subs,
                }
            )
            sub_cursor = sub_end

        mahadashas.append(
            {
                "lord": lord,
                "start": _fmt_dt(cursor),
                "end": _fmt_dt(end_dt),
                "duration_years": round(dur_years, 3),
                "level": 1,
                "subs": subs,
            }
        )
        cursor = end_dt

    now = reference_dt or datetime.now(timezone.utc)
    now_str = _fmt_dt(now)
    current_md = _find_active(mahadashas, now_str)
    current_ad = _find_active(current_md["subs"], now_str) if current_md else None
    current_pd = _find_active(current_ad["subs"], now_str) if current_ad else None

    return {
        "system": "Tribhagi",
        "mode": mode,
        "total_cycle_years": cycle_years,
        "current_md": current_md,
        "current_ad": current_ad,
        "current_pd": current_pd,
        "mahadashas": mahadashas,
    }
