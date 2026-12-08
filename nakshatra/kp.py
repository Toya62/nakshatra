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

# The nine bodies KP significator rules are evaluated for.
PLANETS: tuple[str, ...] = (
    "Sun",
    "Moon",
    "Mars",
    "Mercury",
    "Jupiter",
    "Venus",
    "Saturn",
    "Rahu",
    "Ketu",
)


class KPDesignation(BaseModel):
    """KP Sign-Star-Sub lord tuple for a sidereal longitude."""

    longitude: float
    sign: str
    sign_lord: str
    nakshatra: str
    star_lord: str
    sub_lord: str
    sub_sub_lord: str


def get_kp_designation(sidereal_deg: float) -> KPDesignation:
    """Compute KP Sign Lord, Star Lord, Sub-Lord and Sub-Sub-Lord for a sidereal longitude [0, 360)."""
    lon = sidereal_deg % 360.0
    sign_idx = int(lon // 30.0) % 12
    nak_idx = int(lon // NAKSHATRA_SPAN_DEG) % 27
    star_offset_deg = lon - (nak_idx * NAKSHATRA_SPAN_DEG)

    star_cycle_start = nak_idx % 9
    star_lord = VIMSHOTTARI_CYCLE[star_cycle_start][0]

    acc_deg = 0.0
    sub_lord = star_lord
    sub_cycle_idx = star_cycle_start
    sub_start_deg = 0.0
    sub_span_deg = 0.0
    for offset in range(9):
        lord, years = VIMSHOTTARI_CYCLE[(star_cycle_start + offset) % 9]
        slice_start = acc_deg
        acc_deg += NAKSHATRA_SPAN_DEG * (years / TOTAL_VIMSHOTTARI_YEARS)
        if star_offset_deg < acc_deg or offset == 8:
            sub_lord = lord
            sub_cycle_idx = (star_cycle_start + offset) % 9
            sub_start_deg = slice_start
            sub_span_deg = acc_deg - slice_start
            break

    # Sub-sub-lord: the same Vimshottari subdivision applied one level deeper.
    # The sub-lord's slice of the nakshatra is divided once more into 9 slices
    # proportional to years/120, starting the cycle from the sub-lord itself.
    sub_sub_offset_deg = star_offset_deg - sub_start_deg
    sub_sub_lord = sub_lord
    acc_deg = 0.0
    for offset in range(9):
        lord, years = VIMSHOTTARI_CYCLE[(sub_cycle_idx + offset) % 9]
        acc_deg += sub_span_deg * (years / TOTAL_VIMSHOTTARI_YEARS)
        if sub_sub_offset_deg < acc_deg or offset == 8:
            sub_sub_lord = lord
            break

    return KPDesignation(
        longitude=round(lon, 6),
        sign=SIGNS[sign_idx],
        sign_lord=SIGN_LORDS[sign_idx],
        nakshatra=NAKSHATRAS[nak_idx],
        star_lord=star_lord,
        sub_lord=sub_lord,
        sub_sub_lord=sub_sub_lord,
    )


def get_kp_cusps(cusp_longitudes: list[float]) -> list[dict]:
    """Return the KP designation of each of the 12 Placidus house cusps.

    ``cusp_longitudes`` is the list of 12 cusp longitudes in house order
    (cusp 1 is the ascendant). Each entry carries the house number and the
    full KP designation of the cusp longitude.
    """
    cusps: list[dict] = []
    for i, cusp_lon in enumerate(cusp_longitudes):
        d = get_kp_designation(cusp_lon)
        cusps.append(
            {
                "house": i + 1,
                "longitude": round(cusp_lon % 360.0, 6),
                "sign": d.sign,
                "sign_lord": d.sign_lord,
                "nakshatra": d.nakshatra,
                "star_lord": d.star_lord,
                "sub_lord": d.sub_lord,
                "sub_sub_lord": d.sub_sub_lord,
            }
        )
    return cusps


def get_kp_significators(
    planet_longitudes: dict[str, float], cusp_longitudes: list[float]
) -> dict[str, list[int]]:
    """Return, for each of the nine bodies, the houses it signifies.

    Classical KP significator rules. A planet signifies a house if any of
    these hold for that house's cusp:
      1. Occupancy: the planet's longitude falls in the cusp interval
         [cusp[i], cusp[i+1]) (wrapping past 360 for the 12th house).
      2. Ownership: the planet is the sign lord of the sign on the cusp.
      3. Star lord of the occupant: the planet is the nakshatra (star)
         lord of an occupant planet's position.
      4. Star lord of the owner: the planet is the nakshatra (star) lord
         of the owner planet's position.
    The cusp's own star lord, sub lord and sub-sub lord do NOT make a
    planet a significator; they stay visible in the KP designation and in
    the cusps, where the sub lord decides the outcome. Returns {planet:
    sorted list of house numbers} for all nine bodies.
    """
    cusps = get_kp_cusps(cusp_longitudes)
    n = len(cusps)
    significators: dict[str, set[int]] = {planet: set() for planet in PLANETS}

    for i, cusp in enumerate(cusps):
        house = cusp["house"]
        # Rule 2: ownership, the sign lord of the sign on the cusp.
        owner = cusp["sign_lord"]
        if owner in significators:
            significators[owner].add(house)
        # Rule 1: occupancy in [cusp[i], cusp[i+1]).
        start = cusp["longitude"]
        end = cusps[(i + 1) % n]["longitude"]
        occupants: list[str] = []
        for planet, lon in planet_longitudes.items():
            if planet not in significators:
                continue
            p_lon = lon % 360.0
            if start <= end:
                in_house = start <= p_lon < end
            else:  # interval wraps past 360 degrees
                in_house = p_lon >= start or p_lon < end
            if in_house:
                significators[planet].add(house)
                occupants.append(planet)
        # Rules 3-4: star lords of the occupant(s) and of the owner.
        star_lords: set[str] = set()
        for planet in occupants:
            star_lords.add(get_kp_designation(planet_longitudes[planet]).star_lord)
        if owner in planet_longitudes:
            star_lords.add(get_kp_designation(planet_longitudes[owner]).star_lord)
        for lord in star_lords:
            if lord in significators:
                significators[lord].add(house)

    return {planet: sorted(significators[planet]) for planet in PLANETS}


def build_kp_section(
    planet_longitudes: dict[str, float],
    cusp_longitudes: list[float],
    *,
    ayanamsa: str = "jhora_lahiri",
    house_system: str = "Placidus",
) -> dict:
    """Build the KP section for JSON export.

    Returns {"house_system": "Placidus", "ayanamsa": ..., "designations": ...,
    "cusps": [...], "cusp_sub_lords": {house: sub_lord}, "significators": ...}.
    """
    cusps = get_kp_cusps(cusp_longitudes)
    return {
        "house_system": house_system,
        "ayanamsa": ayanamsa,
        "designations": {
            planet: get_kp_designation(lon).model_dump()
            for planet, lon in planet_longitudes.items()
        },
        "cusps": cusps,
        "cusp_sub_lords": {c["house"]: c["sub_lord"] for c in cusps},
        "significators": get_kp_significators(planet_longitudes, cusp_longitudes),
    }
