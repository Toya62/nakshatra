"""Krishnamurthi Paddhati (KP) Sign, Star, and Sub-Lord calculation adapter."""

from __future__ import annotations

from pydantic import BaseModel

SIGNS: tuple[str, ...] = (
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
)

SIGN_LORDS: tuple[str, ...] = (
    "Mars",
    "Venus",
    "Mercury",
    "Moon",
    "Sun",
    "Mercury",
    "Venus",
    "Mars",
    "Jupiter",
    "Saturn",
    "Saturn",
    "Jupiter",
)

NAKSHATRAS: tuple[str, ...] = (
    "Ashwini",
    "Bharani",
    "Krittika",
    "Rohini",
    "Mrigashira",
    "Ardra",
    "Punarvasu",
    "Pushya",
    "Ashlesha",
    "Magha",
    "Purva Phalguni",
    "Uttara Phalguni",
    "Hasta",
    "Chitra",
    "Swati",
    "Vishakha",
    "Anuradha",
    "Jyeshtha",
    "Mula",
    "Purva Ashadha",
    "Uttara Ashadha",
    "Shravana",
    "Dhanishta",
    "Shatabhisha",
    "Purva Bhadrapada",
    "Uttara Bhadrapada",
    "Revati",
)

VIMSHOTTARI_CYCLE: tuple[tuple[str, int], ...] = (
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

NAKSHATRA_SPAN_DEG = 360.0 / 27.0
TOTAL_VIMSHOTTARI_YEARS = 120.0


class KPDesignation(BaseModel):
    """KP Sign-Star-Sub lord tuple for a sidereal longitude."""

    longitude: float
    sign: str
    sign_lord: str
    nakshatra: str
    star_lord: str
    sub_lord: str


def get_kp_designation(sidereal_deg: float) -> KPDesignation:
    """Compute KP Sign Lord, Star Lord, and Sub-Lord for a sidereal longitude [0, 360)."""
    lon = sidereal_deg % 360.0
    sign_idx = int(lon // 30.0) % 12
    nak_idx = int(lon // NAKSHATRA_SPAN_DEG) % 27
    star_offset_deg = lon - (nak_idx * NAKSHATRA_SPAN_DEG)

    star_cycle_start = nak_idx % 9
    star_lord = VIMSHOTTARI_CYCLE[star_cycle_start][0]

    acc_deg = 0.0
    sub_lord = star_lord
    for offset in range(9):
        lord, years = VIMSHOTTARI_CYCLE[(star_cycle_start + offset) % 9]
        acc_deg += NAKSHATRA_SPAN_DEG * (years / TOTAL_VIMSHOTTARI_YEARS)
        if star_offset_deg < acc_deg or offset == 8:
            sub_lord = lord
            break

    return KPDesignation(
        longitude=round(lon, 6),
        sign=SIGNS[sign_idx],
        sign_lord=SIGN_LORDS[sign_idx],
        nakshatra=NAKSHATRAS[nak_idx],
        star_lord=star_lord,
        sub_lord=sub_lord,
    )
