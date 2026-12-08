"""
Nakshatra Transit (Gochar) Engine
High-precision Vedic transit analysis overlaying current/transit planetary positions
onto natal charts, with classical Gochar rules, Ashtakavarga bindus, Sade Sati,
and Double Transit (Jupiter + Saturn) detection.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import mayaastrolib.vedic.ashtakavarga as vav
import mayaastrolib.vedic.ayanamsa as vaya
import swisseph as swe
from mayaastrolib.chart import Chart
from mayaastrolib.datetime import Datetime
from mayaastrolib.geopos import GeoPos
from pydantic import BaseModel, Field

from nakshatra.core import (
    SIGN_LORDS,
    ZODIAC_SIGNS,
    Ayanamsa,
    ChartData,
    format_tz_offset,
    get_degree_in_sign,
    get_nakshatra,
    get_sign,
)

# Classical Phaladeepika auspicious transit houses from Natal Moon (Chandra Lagna)
FAVORABLE_GOCHAR_HOUSES: dict[str, list[int]] = {
    "Sun": [3, 6, 10, 11],
    "Moon": [1, 3, 6, 7, 10, 11],
    "Mars": [3, 6, 11],
    "Mercury": [2, 4, 6, 8, 10, 11],
    "Jupiter": [2, 5, 7, 9, 11],
    "Venus": [1, 2, 3, 4, 5, 8, 9, 11, 12],
    "Saturn": [3, 6, 11],
    "Rahu": [3, 6, 10, 11],
    "Ketu": [3, 6, 11],
}

# Vedic full planetary aspects by sign count from planet position.
# All planets cast 7th aspect; Mars casts 4th, 7th, 8th;
# Jupiter casts 5th, 7th, 9th; Saturn casts 3rd, 7th, 10th.
VEDIC_ASPECTS: dict[str, list[int]] = {
    "Sun": [7],
    "Moon": [7],
    "Mars": [4, 7, 8],
    "Mercury": [7],
    "Jupiter": [5, 7, 9],
    "Venus": [7],
    "Saturn": [3, 7, 10],
    "Rahu": [5, 7, 9],
    "Ketu": [5, 7, 9],
}


class TransitPlanet(BaseModel):
    """Single planet transit position relative to natal chart."""

    name: str
    sign: str
    sign_lord: str
    longitude: float
    degree_in_sign: float
    nakshatra: str
    pada: int
    retrograde: bool
    speed: float
    house_from_lagna: int = Field(
        ..., description="Transit house relative to natal Ascendant (1-12)"
    )
    house_from_moon: int = Field(
        ..., description="Transit house relative to natal Moon / Chandra Lagna (1-12)"
    )
    sav_bindus: int | None = Field(
        None, description="Sarvashtakavarga bindus in transited sign (>=28 favorable)"
    )
    bav_bindus: int | None = Field(
        None,
        description="Planet's own Bhinnashtakavarga bindus in transited sign (>=4 favorable)",
    )
    is_favorable_gochar: bool = Field(
        ..., description="Whether transit is in an auspicious house from Moon per Phaladeepika"
    )
    kakshya_lord: str | None = Field(
        default=None, description="Ruling planet of current 3°45' Ashtakavarga division"
    )
    kakshya_index: int | None = Field(
        default=None,
        description="Kakshya index 0-7 (Saturn, Jupiter, Mars, Sun, Venus, Mercury, Moon, Lagna)",
    )
    kakshya_range: str | None = Field(
        default=None, description="Arc range within sign, e.g. '00°00' - 03°45''"
    )
    kakshya_has_bindu: bool | None = Field(
        default=None,
        description="Whether current Kakshya lord contributes a bindu in natal BAV (auspicious sub-transit)",
    )


class SadeSatiInfo(BaseModel):
    """Saturn Sade Sati and special transit affliction status."""

    is_active: bool
    # Phases: "Rising (12th from Moon)", "Peak (Janma Shani / 1st from Moon)",
    # "Setting (2nd from Moon)"
    phase: str | None = None
    is_ashtama_shani: bool = False  # Saturn in 8th from Moon
    is_kantaka_shani: bool = False  # Saturn in 4th or 10th from Moon
    saturn_sign: str
    natal_moon_sign: str
    house_from_moon: int


class TransitReport(BaseModel):
    """Complete transit analysis relative to natal chart."""

    transit_time: str
    natal_birth_time: str
    natal_lagna_sign: str
    natal_moon_sign: str
    ayanamsa: str
    planets: list[TransitPlanet]
    sade_sati: SadeSatiInfo
    jupiter_gochar: dict
    double_transit_houses: list[int] = Field(
        default_factory=list,
        description="Houses simultaneously aspected by Transit Jupiter & Transit Saturn",
    )
    kakshya_summary: list[dict] = Field(
        default_factory=list,
        description="Kakshya transit breakdown for 7 classical planets",
    )

    def to_table(self) -> str:
        """Render transit analysis as formatted ASCII table."""
        lines = []
        lines.append("=" * 86)
        lines.append("                         VEDIC TRANSIT (GOCHAR) REPORT")
        lines.append("=" * 86)
        lines.append(f" Transit Timestamp   : {self.transit_time}")
        lines.append(
            f" Natal Birth Lagna   : {self.natal_lagna_sign} | Natal Moon: {self.natal_moon_sign}"
        )
        lines.append(f" Ayanamsa Used       : {self.ayanamsa.upper()}")
        lines.append("-" * 86)

        # Sade Sati Banner
        ss = self.sade_sati
        if ss.is_active:
            lines.append(f" SADE SATI ALERT     : ACTIVE - {ss.phase} (Saturn in {ss.saturn_sign})")
        elif ss.is_ashtama_shani:
            lines.append(
                f" ASHTAMA SHANI ALERT : ACTIVE - Saturn in 8th from Moon ({ss.saturn_sign})"
            )
        elif ss.is_kantaka_shani:
            lines.append(
                f" KANTAKA SHANI ALERT : ACTIVE - "
                f"Saturn in {ss.house_from_moon}th from Moon ({ss.saturn_sign})"
            )
        else:
            lines.append(
                f" SADE SATI STATUS    : Inactive "
                f"(Saturn in {ss.saturn_sign}, {ss.house_from_moon}th from Moon)"
            )

        jg = self.jupiter_gochar
        j_status = "AUSPICIOUS" if jg.get("favorable") else "Neutral / Introspective"
        lines.append(
            f" JUPITER GOCHAR      : In {jg.get('sign')} "
            f"({jg.get('house_from_moon')}th from Moon) -> {j_status}"
        )

        if self.double_transit_houses:
            dt_str = ", ".join(f"House {h}" for h in self.double_transit_houses)
            lines.append(
                f" DOUBLE TRANSIT      : Jupiter + Saturn both aspect "
                f"{dt_str} (High event manifestation)"
            )
        lines.append("-" * 86)

        # Planetary Transits Table
        lines.append(" TRANSITING GRAHA POSITIONS")
        lines.append("-" * 86)
        lines.append(
            f"{'Planet':<10} {'Sign':<12} {'Deg':<10} "
            f"{'From Lagna':<12} {'From Moon':<12} {'SAV/BAV':<9} {'Gochar':<10}"
        )
        lines.append("-" * 86)
        for p in self.planets:
            r_flag = "(R)" if p.retrograde else "   "
            p_name = f"{p.name} {r_flag}"
            h_lagna = f"H{p.house_from_lagna} ({p.sign[:3]})"
            h_moon = f"H{p.house_from_moon} ({p.sign[:3]})"
            sav_bav = f"{p.sav_bindus or '-'}/{p.bav_bindus or '-'}"
            g_eval = "FAVORABLE" if p.is_favorable_gochar else "Challenging"
            deg_str = f"{p.degree_in_sign:05.2f}°"
            lines.append(
                f"{p_name:<10} {p.sign:<12} {deg_str:<10} "
                f"{h_lagna:<12} {h_moon:<12} {sav_bav:<9} {g_eval:<10}"
            )
        lines.append("=" * 86)

        if self.kakshya_summary:
            lines.append(" GOCHARA KAKSHYAS (ASHTAKAVARGA SUB-TRANSITS)")
            lines.append("-" * 86)
            lines.append(
                f"{'Planet':<10} {'Sign':<12} {'Kakshya Lord':<14} {'Range':<18} {'Bindu':<8} Status"
            )
            lines.append("-" * 86)
            for k in self.kakshya_summary:
                b_str = "1 (Yes)" if k.get("has_bindu") else "0 (No)"
                lines.append(
                    f"{k['planet']:<10} {k['sign']:<12} {k['kakshya_lord']:<14} "
                    f"{k['degree_range']:<18} {b_str:<8} {k['status']}"
                )
            lines.append("=" * 86)

        return "\n".join(lines)


class TransitEvent(BaseModel):
    """An astrological transit event (ingress, station, or Chandrashtama)."""

    event_type: str = Field(..., description="ingress, station, or chandrashtama")
    planet: str
    date: str
    sign_from: str | None = None
    sign_to: str | None = None
    house_from_lagna: int | None = None
    house_from_moon: int | None = None
    direction: str | None = None  # "retrograde" or "direct"
    description: str


class ChandrashtamaPeriod(BaseModel):
    """Period where transiting Moon occupies the 8th house from natal Moon."""

    sign: str
    start_date: str
    end_date: str
    house_from_moon: int = 8
    description: str = (
        "Moon transiting 8th from natal Moon; classical period of heightened emotional volatility; "
        "avoid high-risk speculation and impulsive contracts."
    )


class TransitWindowReport(BaseModel):
    """Multi-day transit window scan (ingresses, planetary stations, Chandrashtama)."""

    start_date: str
    end_date: str
    days_scanned: int
    natal_lagna_sign: str
    natal_moon_sign: str
    events: list[TransitEvent] = Field(default_factory=list)
    chandrashtama_periods: list[ChandrashtamaPeriod] = Field(default_factory=list)
    summary: str = ""


def evaluate_sade_sati_state(moon_sign: str, saturn_sign: str) -> tuple[bool, str | None, int]:
    """Canonical Sade Sati evaluation: returns (is_active, phase_label, house_from_moon)."""
    moon_idx = ZODIAC_SIGNS.index(moon_sign)
    sat_idx = ZODIAC_SIGNS.index(saturn_sign)
    house_from_moon = ((sat_idx - moon_idx) % 12) + 1
    if house_from_moon == 12:
        return True, "Rising (12th from Moon)", house_from_moon
    if house_from_moon == 1:
        return True, "Peak / Janma Shani (1st from Moon)", house_from_moon
    if house_from_moon == 2:
        return True, "Setting (2nd from Moon)", house_from_moon
    return False, None, house_from_moon


def compute_double_transit_houses(
    saturn_sign_idx: int,
    jupiter_sign_idx: int,
    reference_sign_idx: int,
) -> list[int]:
    """Canonical Double Transit: houses from reference sign aspected/occupied by both Saturn and Jupiter."""
    sat_aspected_signs = {saturn_sign_idx} | {((saturn_sign_idx + asp - 1) % 12) for asp in (3, 7, 10)}
    jup_aspected_signs = {jupiter_sign_idx} | {((jupiter_sign_idx + asp - 1) % 12) for asp in (5, 7, 9)}
    double_aspected_signs = sat_aspected_signs & jup_aspected_signs
    return sorted(((s_idx - reference_sign_idx) % 12) + 1 for s_idx in double_aspected_signs)


def calculate_transits(
    natal_chart: ChartData,
    transit_date: datetime | None = None,
    transit_latitude: float | None = None,
    transit_longitude: float | None = None,
) -> TransitReport:
    """
    Calculate Vedic planetary transits overlaying current/specified sky positions on natal chart.
    Uses exact same ayanamsa as natal chart (default: jhora_lahiri).
    """
    b = natal_chart.birth_data
    t_lat = transit_latitude if transit_latitude is not None else b.latitude
    t_lon = transit_longitude if transit_longitude is not None else b.longitude

    if transit_date is None:
        t_dt = datetime.now(ZoneInfo(b.timezone))
    elif transit_date.tzinfo is None:
        t_dt = transit_date.replace(tzinfo=ZoneInfo(b.timezone))
    else:
        t_dt = transit_date

    # Setup mayaastrolib Datetime & GeoPos
    t_td = t_dt.utcoffset()
    offset_sec = t_td.total_seconds() if t_td is not None else 0
    t_h = t_dt.hour + (t_dt.minute / 60.0) + (t_dt.second / 3600.0)
    t_tz_str = format_tz_offset(offset_sec)

    m_dt = Datetime([t_dt.year, t_dt.month, t_dt.day], t_h, t_tz_str)
    m_pos = GeoPos(t_lat, t_lon)

    # Use natal ayanamsa
    maya_ayanamsa = (
        "lahiri" if natal_chart.ayanamsa == Ayanamsa.JHORA_LAHIRI else natal_chart.ayanamsa.value
    )
    ayan_offset = (56.5318 / 3600.0) if natal_chart.ayanamsa == Ayanamsa.JHORA_LAHIRI else 0.0

    m_chart = Chart(
        m_dt,
        m_pos,
        IDs=["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "North Node"],
        zodiac="sidereal",
        ayanamsa=maya_ayanamsa,
        hsys="Whole Sign",
    )

    t_jd = m_dt.jd
    natal_asc_idx = ZODIAC_SIGNS.index(natal_chart.ascendant.sign)
    natal_moon = next(p for p in natal_chart.planets if p.name == "Moon")
    natal_moon_idx = ZODIAC_SIGNS.index(natal_moon.sign)

    # Process transiting planets
    transit_planets: list[TransitPlanet] = []
    transiting_signs_by_planet: dict[str, int] = {}

    swe_bodies = {
        "Sun": swe.SUN,
        "Moon": swe.MOON,
        "Mars": swe.MARS,
        "Mercury": swe.MERCURY,
        "Jupiter": swe.JUPITER,
        "Venus": swe.VENUS,
        "Saturn": swe.SATURN,
    }

    sav_list = natal_chart.ashtakavarga.sarvashtakavarga if natal_chart.ashtakavarga else None
    bav_dict = natal_chart.ashtakavarga.bhinnashtakavarga if natal_chart.ashtakavarga else {}

    signs_for_prastara = {
        p.name: ZODIAC_SIGNS.index(p.sign)
        for p in natal_chart.planets
        if p.name in vav.ASHTAKAVARGA_PLANETS
    }
    signs_for_prastara[vav.ASCENDANT] = natal_asc_idx
    kakshya_summary_list: list[dict] = []

    for name in ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]:
        raw = m_chart.get(name)
        # JHora offset is ADDED, as in core.py (JHora Lahiri is smaller than
        # standard Lahiri); subtracting put transits ~113" from the natal chart.
        lon = (raw.lon + ayan_offset) % 360.0
        sign = get_sign(lon)
        sign_idx = ZODIAC_SIGNS.index(sign)
        transiting_signs_by_planet[name] = sign_idx
        deg_in_sign = get_degree_in_sign(lon)
        nak, lord, pada = get_nakshatra(lon)

        # Speed and retrograde from pyswisseph
        swe_body = swe_bodies[name]
        calc = swe.calc_ut(t_jd, swe_body, swe.FLG_SWIEPH | swe.FLG_SPEED)
        speed = calc[0][3]
        retro = speed < 0

        # Houses from natal Lagna & natal Moon
        h_lagna = ((sign_idx - natal_asc_idx) % 12) + 1
        h_moon = ((sign_idx - natal_moon_idx) % 12) + 1

        sav_val = sav_list[sign_idx] if sav_list else None
        bav_val = bav_dict.get(name, [])[sign_idx] if name in bav_dict else None
        is_fav = h_moon in FAVORABLE_GOCHAR_HOUSES.get(name, [])

        # Kakshya transit analysis (VedAstro Gochara Kakshas)
        kak_lord = None
        kak_active = None
        kak_idx = None
        kak_range = None
        if name in vav.ASHTAKAVARGA_PLANETS and signs_for_prastara:
            try:
                prastara = vav.bhinnashtakavarga_prastara(name, signs_for_prastara)
                kak_lord, kak_active = vav.kakshya_transit_active(prastara, lon)
                kak_idx = int(deg_in_sign / vav.KAKSHYA_WIDTH_DEG)
                if kak_idx > 7:
                    kak_idx = 7
                s_deg = kak_idx * 3.75
                e_deg = (kak_idx + 1) * 3.75
                kak_range = f"{int(s_deg):02d}°{int((s_deg % 1) * 60):02d}' - {int(e_deg):02d}°{int((e_deg % 1) * 60):02d}'"
                kakshya_summary_list.append(
                    {
                        "planet": name,
                        "sign": sign,
                        "kakshya_lord": kak_lord,
                        "kakshya_index": kak_idx,
                        "degree_range": kak_range,
                        "has_bindu": kak_active,
                        "status": "Auspicious (Bindu present)"
                        if kak_active
                        else "Afflicted / Delay (0 bindu)",
                    }
                )
            except Exception:
                pass

        transit_planets.append(
            TransitPlanet(
                name=name,
                sign=sign,
                sign_lord=SIGN_LORDS[sign],
                longitude=round(lon, 6),
                degree_in_sign=round(deg_in_sign, 6),
                nakshatra=nak,
                pada=pada,
                retrograde=retro,
                speed=round(speed, 6),
                house_from_lagna=h_lagna,
                house_from_moon=h_moon,
                sav_bindus=sav_val,
                bav_bindus=bav_val,
                is_favorable_gochar=is_fav,
                kakshya_lord=kak_lord,
                kakshya_index=kak_idx,
                kakshya_range=kak_range,
                kakshya_has_bindu=kak_active,
            )
        )

    # Rahu & Ketu
    rahu_raw = m_chart.get("North Node")
    rahu_lon = (rahu_raw.lon + ayan_offset) % 360.0
    rahu_sign = get_sign(rahu_lon)
    rahu_sign_idx = ZODIAC_SIGNS.index(rahu_sign)
    transiting_signs_by_planet["Rahu"] = rahu_sign_idx
    rahu_nak, _, rahu_pada = get_nakshatra(rahu_lon)
    rahu_h_lagna = ((rahu_sign_idx - natal_asc_idx) % 12) + 1
    rahu_h_moon = ((rahu_sign_idx - natal_moon_idx) % 12) + 1

    transit_planets.append(
        TransitPlanet(
            name="Rahu",
            sign=rahu_sign,
            sign_lord=SIGN_LORDS[rahu_sign],
            longitude=round(rahu_lon, 6),
            degree_in_sign=round(get_degree_in_sign(rahu_lon), 6),
            nakshatra=rahu_nak,
            pada=rahu_pada,
            retrograde=True,
            speed=-0.053,
            house_from_lagna=rahu_h_lagna,
            house_from_moon=rahu_h_moon,
            sav_bindus=sav_list[rahu_sign_idx] if sav_list else None,
            bav_bindus=None,
            is_favorable_gochar=rahu_h_moon in FAVORABLE_GOCHAR_HOUSES["Rahu"],
        )
    )

    ketu_lon = (rahu_lon + 180.0) % 360.0
    ketu_sign = get_sign(ketu_lon)
    ketu_sign_idx = ZODIAC_SIGNS.index(ketu_sign)
    transiting_signs_by_planet["Ketu"] = ketu_sign_idx
    ketu_nak, _, ketu_pada = get_nakshatra(ketu_lon)
    ketu_h_lagna = ((ketu_sign_idx - natal_asc_idx) % 12) + 1
    ketu_h_moon = ((ketu_sign_idx - natal_moon_idx) % 12) + 1

    transit_planets.append(
        TransitPlanet(
            name="Ketu",
            sign=ketu_sign,
            sign_lord=SIGN_LORDS[ketu_sign],
            longitude=round(ketu_lon, 6),
            degree_in_sign=round(get_degree_in_sign(ketu_lon), 6),
            nakshatra=ketu_nak,
            pada=ketu_pada,
            retrograde=True,
            speed=-0.053,
            house_from_lagna=ketu_h_lagna,
            house_from_moon=ketu_h_moon,
            sav_bindus=sav_list[ketu_sign_idx] if sav_list else None,
            bav_bindus=None,
            is_favorable_gochar=ketu_h_moon in FAVORABLE_GOCHAR_HOUSES["Ketu"],
        )
    )

    # 1. Sade Sati Analysis
    saturn_transit = next(p for p in transit_planets if p.name == "Saturn")
    sade_sati_active, sade_sati_phase, sat_h_moon = evaluate_sade_sati_state(
        natal_moon.sign, saturn_transit.sign
    )

    sade_sati_info = SadeSatiInfo(
        is_active=sade_sati_active,
        phase=sade_sati_phase,
        is_ashtama_shani=(sat_h_moon == 8),
        is_kantaka_shani=(sat_h_moon in (4, 10)),
        saturn_sign=saturn_transit.sign,
        natal_moon_sign=natal_moon.sign,
        house_from_moon=sat_h_moon,
    )

    # 2. Jupiter Gochar
    jup_transit = next(p for p in transit_planets if p.name == "Jupiter")
    jupiter_gochar = {
        "sign": jup_transit.sign,
        "house_from_lagna": jup_transit.house_from_lagna,
        "house_from_moon": jup_transit.house_from_moon,
        "favorable": jup_transit.is_favorable_gochar,
        "sav_bindus": jup_transit.sav_bindus,
        "bav_bindus": jup_transit.bav_bindus,
    }

    # 3. Double Transit Detection (Signs aspected by BOTH Saturn and Jupiter)
    sat_sign_idx = transiting_signs_by_planet["Saturn"]
    jup_sign_idx = transiting_signs_by_planet["Jupiter"]
    double_transit_houses = compute_double_transit_houses(
        sat_sign_idx, jup_sign_idx, natal_asc_idx
    )

    return TransitReport(
        transit_time=t_dt.strftime("%Y-%m-%d %H:%M:%S"),
        natal_birth_time=(
            f"{b.year:04d}-{b.month:02d}-{b.day:02d} {b.hour:02d}:{b.minute:02d}:{b.second:02d}"
        ),
        natal_lagna_sign=natal_chart.ascendant.sign,
        natal_moon_sign=natal_moon.sign,
        ayanamsa=natal_chart.ayanamsa.value,
        planets=transit_planets,
        sade_sati=sade_sati_info,
        jupiter_gochar=jupiter_gochar,
        double_transit_houses=double_transit_houses,
        kakshya_summary=kakshya_summary_list,
    )


# Reference JD used only to snapshot/restore the process-global sidereal
# mode: pyswisseph exposes no get_sid_mode, but the mode is observable
# through the ayanamsa value, which differs per supported mode at any JD.
_SIDEREAL_MODE_REF_JD = 2451545.0  # J2000.0


def _restore_sidereal_mode(prev_ayanamsa: float) -> None:
    """Restore the sidereal mode that produced ``prev_ayanamsa``.

    Tries each supported mode and keeps the one whose ayanamsa value at the
    reference JD matches; if none matches (e.g. a user-defined mode was
    active), falls back to the pyswisseph process default, Fagan-Bradley.
    """
    with vaya._AYANAMSA_LOCK:
        for mode in vaya._AYANAMSA_TO_SWE_MODE.values():
            swe.set_sid_mode(mode)
            if abs(swe.get_ayanamsa_ut(_SIDEREAL_MODE_REF_JD) - prev_ayanamsa) < 1e-6:
                return
        swe.set_sid_mode(swe.SIDM_FAGAN_BRADLEY)


def scan_transit_window(
    natal_chart: ChartData,
    start_date: datetime | None = None,
    days: int = 30,
) -> TransitWindowReport:
    """Scan upcoming transit window for planetary ingresses, stations, and Chandrashtama.

    Parameters:
        natal_chart: Seeker's natal ChartData
        start_date: Starting datetime (defaults to now in natal timezone)
        days: Number of days to scan (default 30 days)

    Returns:
        TransitWindowReport containing list of events, Chandrashtama periods, and summary.

    The scan uses the natal chart's ayanamsa (not a hardcoded Lahiri) and
    restores the process-global sidereal mode afterwards.
    """
    base_ayanamsa = (
        "lahiri"
        if natal_chart.ayanamsa == Ayanamsa.JHORA_LAHIRI
        else natal_chart.ayanamsa.value
    )
    natal_mode = vaya._swe_mode_for(base_ayanamsa)
    with vaya._AYANAMSA_LOCK:
        prev_ayanamsa = swe.get_ayanamsa_ut(_SIDEREAL_MODE_REF_JD)
        swe.set_sid_mode(natal_mode)
    try:
        return _scan_transit_window_impl(natal_chart, start_date, days)
    finally:
        _restore_sidereal_mode(prev_ayanamsa)


def _scan_transit_window_impl(
    natal_chart: ChartData,
    start_date: datetime | None = None,
    days: int = 30,
) -> TransitWindowReport:
    """Scan implementation; assumes the natal sidereal mode is already set
    by scan_transit_window (which also restores it afterwards)."""
    b = natal_chart.birth_data
    if start_date is None:
        start_dt = datetime.now(ZoneInfo(b.timezone))
    elif start_date.tzinfo is None:
        start_dt = start_date.replace(tzinfo=ZoneInfo(b.timezone))
    else:
        start_dt = start_date

    end_dt = start_dt + timedelta(days=days)

    # JHora offset for longitudes, matching the core.py convention
    # (JHora Lahiri is 56.5318" smaller than standard Lahiri).
    ayan_offset = (56.5318 / 3600.0) if natal_chart.ayanamsa == Ayanamsa.JHORA_LAHIRI else 0.0

    # Initial JD at start date 12:00 UTC
    t_start_utc = start_dt.astimezone(ZoneInfo("UTC"))
    jd_0 = swe.julday(
        t_start_utc.year,
        t_start_utc.month,
        t_start_utc.day,
        t_start_utc.hour + (t_start_utc.minute / 60.0) + (t_start_utc.second / 3600.0),
    )

    natal_asc_idx = ZODIAC_SIGNS.index(natal_chart.ascendant.sign)
    natal_moon = next(p for p in natal_chart.planets if p.name == "Moon")
    natal_moon_idx = ZODIAC_SIGNS.index(natal_moon.sign)
    chandrashtama_sign_idx = (natal_moon_idx + 7) % 12
    chandrashtama_sign_name = ZODIAC_SIGNS[chandrashtama_sign_idx]

    swe_bodies: dict[str, int] = {
        "Sun": swe.SUN,
        "Mars": swe.MARS,
        "Mercury": swe.MERCURY,
        "Jupiter": swe.JUPITER,
        "Venus": swe.VENUS,
        "Saturn": swe.SATURN,
        "Rahu": swe.MEAN_NODE,
    }

    # Record initial states (sign_index, is_retrograde)
    prev_states: dict[str, tuple[int, bool]] = {}
    for name, p_id in swe_bodies.items():
        res, _ = swe.calc_ut(jd_0, p_id, swe.FLG_SIDEREAL | swe.FLG_SWIEPH | swe.FLG_SPEED)
        lon = (res[0] + ayan_offset) % 360.0
        s_idx = int(lon // 30)
        speed = res[3]
        prev_states[name] = (s_idx, speed < 0)

    events: list[TransitEvent] = []

    # Step through daily windows
    for d in range(1, days + 1):
        jd_d = jd_0 + d
        dt_d = start_dt + timedelta(days=d)
        date_str = dt_d.strftime("%Y-%m-%d")

        for name, p_id in swe_bodies.items():
            res, _ = swe.calc_ut(jd_d, p_id, swe.FLG_SIDEREAL | swe.FLG_SWIEPH | swe.FLG_SPEED)
            lon = (res[0] + ayan_offset) % 360.0
            s_idx = int(lon // 30)
            speed = res[3]
            is_retro = speed < 0

            p_s_idx, p_retro = prev_states[name]

            # Ingress check
            if s_idx != p_s_idx:
                sign_from = ZODIAC_SIGNS[p_s_idx]
                sign_to = ZODIAC_SIGNS[s_idx]
                h_lagna = ((s_idx - natal_asc_idx) % 12) + 1
                h_moon = ((s_idx - natal_moon_idx) % 12) + 1
                desc = (
                    f"{name} ingresses from {sign_from} into {sign_to} "
                    f"(House {h_lagna} from Lagna, House {h_moon} from Moon)"
                )
                if name == "Sun" and sign_to == "Libra":
                    desc += " [Debilitation / Neecha - vitality & authority stress]"
                elif name == "Sun" and sign_to == "Aries":
                    desc += " [Exaltation / Uccha - peak vitality & executive power]"
                elif name == "Jupiter" and sign_to == "Cancer":
                    desc += " [Exaltation / Uccha - peak wisdom & divine grace]"
                elif name == "Jupiter" and sign_to == "Capricorn":
                    desc += " [Debilitation / Neecha - ethics & financial caution]"

                events.append(
                    TransitEvent(
                        event_type="ingress",
                        planet=name,
                        date=date_str,
                        sign_from=sign_from,
                        sign_to=sign_to,
                        house_from_lagna=h_lagna,
                        house_from_moon=h_moon,
                        description=desc,
                    )
                )

            # Planetary station check (retrograde / direct)
            if name not in ("Sun", "Rahu"):
                if not p_retro and is_retro:
                    h_lagna = ((s_idx - natal_asc_idx) % 12) + 1
                    h_moon = ((s_idx - natal_moon_idx) % 12) + 1
                    events.append(
                        TransitEvent(
                            event_type="station",
                            planet=name,
                            date=date_str,
                            direction="retrograde",
                            sign_to=ZODIAC_SIGNS[s_idx],
                            house_from_lagna=h_lagna,
                            house_from_moon=h_moon,
                            description=f"{name} halts and turns RETROGRADE in {ZODIAC_SIGNS[s_idx]} (House {h_lagna} from Lagna)",
                        )
                    )
                elif p_retro and not is_retro:
                    h_lagna = ((s_idx - natal_asc_idx) % 12) + 1
                    h_moon = ((s_idx - natal_moon_idx) % 12) + 1
                    events.append(
                        TransitEvent(
                            event_type="station",
                            planet=name,
                            date=date_str,
                            direction="direct",
                            sign_to=ZODIAC_SIGNS[s_idx],
                            house_from_lagna=h_lagna,
                            house_from_moon=h_moon,
                            description=f"{name} stations and resumes DIRECT motion in {ZODIAC_SIGNS[s_idx]} (House {h_lagna} from Lagna)",
                        )
                    )

            prev_states[name] = (s_idx, is_retro)

    # Chandrashtama scan (Moon in 8th from natal Moon) at 3-hour resolution
    chandrashtama_periods: list[ChandrashtamaPeriod] = []
    in_c = False
    start_c_dt: datetime | None = None
    steps = days * 8

    for s in range(steps + 1):
        jd_s = jd_0 + (s * 0.125)
        dt_s = start_dt + timedelta(hours=s * 3)
        res_m, _ = swe.calc_ut(jd_s, swe.MOON, swe.FLG_SIDEREAL | swe.FLG_SWIEPH)
        m_s_idx = int(((res_m[0] + ayan_offset) % 360.0) // 30)

        if m_s_idx == chandrashtama_sign_idx:
            if not in_c:
                in_c = True
                start_c_dt = dt_s
        else:
            if in_c and start_c_dt is not None:
                in_c = False
                cp = ChandrashtamaPeriod(
                    sign=chandrashtama_sign_name,
                    start_date=start_c_dt.strftime("%Y-%m-%d %H:%M"),
                    end_date=dt_s.strftime("%Y-%m-%d %H:%M"),
                )
                chandrashtama_periods.append(cp)
                events.append(
                    TransitEvent(
                        event_type="chandrashtama",
                        planet="Moon",
                        date=start_c_dt.strftime("%Y-%m-%d"),
                        sign_to=chandrashtama_sign_name,
                        house_from_moon=8,
                        description=(
                            f"Chandrashtama begins: Transiting Moon occupies 8th from natal Moon ({chandrashtama_sign_name}) "
                            f"from {cp.start_date} to {cp.end_date}. Heightened sensitivity; avoid volatile speculation or disputes."
                        ),
                    )
                )

    if in_c and start_c_dt is not None:
        cp = ChandrashtamaPeriod(
            sign=chandrashtama_sign_name,
            start_date=start_c_dt.strftime("%Y-%m-%d %H:%M"),
            end_date=end_dt.strftime("%Y-%m-%d %H:%M"),
        )
        chandrashtama_periods.append(cp)
        events.append(
            TransitEvent(
                event_type="chandrashtama",
                planet="Moon",
                date=start_c_dt.strftime("%Y-%m-%d"),
                sign_to=chandrashtama_sign_name,
                house_from_moon=8,
                description=(
                    f"Chandrashtama active: Transiting Moon in 8th from natal Moon ({chandrashtama_sign_name}) "
                    f"from {cp.start_date} to {cp.end_date}."
                ),
            )
        )

    # Sort events chronologically
    events.sort(key=lambda e: e.date)

    # Format summary
    summary_parts = [
        f"Window {start_dt.strftime('%Y-%m-%d')} to {end_dt.strftime('%Y-%m-%d')} ({days} days):",
        f"{len(events)} planetary transit triggers detected for {natal_chart.ascendant.sign} Lagna / {natal_moon.sign} Chandra Lagna.",
    ]
    if chandrashtama_periods:
        c_strs = [f"{p.start_date} to {p.end_date}" for p in chandrashtama_periods]
        summary_parts.append(
            f"Chandrashtama (Moon in {chandrashtama_sign_name}): {'; '.join(c_strs)}."
        )

    return TransitWindowReport(
        start_date=start_dt.strftime("%Y-%m-%d"),
        end_date=end_dt.strftime("%Y-%m-%d"),
        days_scanned=days,
        natal_lagna_sign=natal_chart.ascendant.sign,
        natal_moon_sign=natal_moon.sign,
        events=events,
        chandrashtama_periods=chandrashtama_periods,
        summary=" ".join(summary_parts),
    )


# ---------------------------------------------------------------------------
# Sade Sati / double-transit date scan and natal kakshya table
# ---------------------------------------------------------------------------

def scan_sade_sati_and_double_transit(
    natal_chart: ChartData,
    reference_date: datetime | None = None,
    years_back: int = 10,
    years_forward: int = 10,
) -> dict:
    """Ingress-based scan for Sade Sati periods and double-transit windows.

    Scans from ``years_back`` years before ``reference_date`` to
    ``years_forward`` years after it (defaults: 10 years each way, about
    20 years total). Instead of stepping one day at a time, Saturn's and
    Jupiter's sign ingresses are found by monthly sampling bisected to
    the day, and the periods/windows are derived from the resulting sign
    timelines. Within any interval between consecutive ingresses both
    planets' signs are fixed, so the aspect condition is evaluated once
    per interval. This needs only a few hundred ``swe.calc_ut`` calls
    instead of about 7,300 days x 2 planets.

    Parameters:
        natal_chart: Seeker's natal ChartData (Moon sign drives Sade Sati,
            Ascendant sign drives the double-transit houses).
        reference_date: Centre of the scan window; defaults to now (UTC).
            A naive datetime is read as UTC; an aware one is converted.
        years_back: Years to scan before the reference date.
        years_forward: Years to scan after the reference date.

    Returns:
        {"sade_sati_periods": [{"phase": "Rising" | "Peak" | "Setting",
                                 "start": "YYYY-MM-DD", "end": "YYYY-MM-DD",
                                 "saturn_sign": str}],
         "double_transit_windows": [{"houses": [int],
                                     "start": "YYYY-MM-DD",
                                     "end": "YYYY-MM-DD"}]}
        Consecutive days with the same Sade Sati phase, or the same set of
        double-transited houses, are merged into one period/window. A
        period is cut at the scan boundaries, so a period touching a
        boundary may continue beyond the scanned window.

    The scan uses the natal chart's ayanamsa (not a hardcoded Lahiri) and
    restores the process-global sidereal mode afterwards, mirroring
    ``scan_transit_window``.
    """
    base_ayanamsa = (
        "lahiri"
        if natal_chart.ayanamsa == Ayanamsa.JHORA_LAHIRI
        else natal_chart.ayanamsa.value
    )
    natal_mode = vaya._swe_mode_for(base_ayanamsa)
    with vaya._AYANAMSA_LOCK:
        prev_ayanamsa = swe.get_ayanamsa_ut(_SIDEREAL_MODE_REF_JD)
        swe.set_sid_mode(natal_mode)
    try:
        return _scan_sade_sati_and_double_transit_impl(
            natal_chart, reference_date, years_back, years_forward
        )
    finally:
        _restore_sidereal_mode(prev_ayanamsa)


def _sign_at_noon(day_index: int, jd_0: float, planet: int, ayan_offset: float) -> int:
    """Sidereal sign index (0-11) of ``planet`` at noon on ``jd_0 + day_index``.

    Mirrors the old day-step scan's longitude read exactly: the same
    ``swe.calc_ut`` flags and the same JHora ayanamsa offset.
    """
    res, _ = swe.calc_ut(
        jd_0 + day_index, planet, swe.FLG_SIDEREAL | swe.FLG_SWIEPH | swe.FLG_SPEED
    )
    return int(((res[0] + ayan_offset) % 360.0) // 30)


def _sign_timeline(
    planet: int,
    total_days: int,
    jd_0: float,
    ayan_offset: float,
    coarse_step_days: int = 30,
) -> list[tuple[int, int]]:
    """Sign timeline of ``planet`` over ``[0, total_days]`` as (start_day, sign) segments.

    The sign is sampled monthly, and every sign change is bisected to the
    exact day, so the timeline matches a day-by-day scan except for a sign
    excursion that starts and ends inside one monthly bracket (a full
    out-and-back crossing shorter than the coarse step), which monthly
    sampling cannot see. Saturn and Jupiter move slowly enough that such
    an excursion is not expected in practice.
    """
    sample_days = list(range(0, total_days + 1, coarse_step_days))
    if sample_days[-1] != total_days:
        sample_days.append(total_days)
    sample_signs = [_sign_at_noon(d, jd_0, planet, ayan_offset) for d in sample_days]
    segments: list[tuple[int, int]] = [(0, sample_signs[0])]
    for k in range(len(sample_days) - 1):
        d0, d1 = sample_days[k], sample_days[k + 1]
        s0, s1 = sample_signs[k], sample_signs[k + 1]
        lo_day, lo_sign = d0, s0
        while lo_sign != s1:
            # Bisect the first day in (lo_day, d1] whose sign differs from lo_sign.
            # Track the sign of b so the ingress day is not evaluated twice.
            a, b, b_sign = lo_day, d1, s1
            while b - a > 1:
                mid = (a + b) // 2
                mid_sign = _sign_at_noon(mid, jd_0, planet, ayan_offset)
                if mid_sign == lo_sign:
                    a = mid
                else:
                    b, b_sign = mid, mid_sign
            new_sign = b_sign
            segments.append((b, new_sign))
            lo_day, lo_sign = b, new_sign
    return segments


def _double_transit_houses(sat_idx: int, jup_idx: int, natal_asc_idx: int) -> tuple[int, ...]:
    """Houses from natal Lagna aspected by BOTH Saturn and Jupiter.

    Same aspect sets as calculate_transits and the old day-step scan:
    Saturn aspects its sign plus 3rd, 7th, 10th; Jupiter aspects its sign
    plus 5th, 7th, 9th.
    """
    sat_aspected = {
        sat_idx,
        (sat_idx + 2) % 12,
        (sat_idx + 6) % 12,
        (sat_idx + 9) % 12,
    }
    jup_aspected = {
        jup_idx,
        (jup_idx + 4) % 12,
        (jup_idx + 6) % 12,
        (jup_idx + 8) % 12,
    }
    return tuple(
        sorted(((s_idx - natal_asc_idx) % 12) + 1 for s_idx in sat_aspected & jup_aspected)
    )


def _sign_on_day(segments: list[tuple[int, int]], day: int) -> int:
    """Sign in force on ``day`` from a (start_day, sign) segment timeline."""
    sign = segments[0][1]
    for start_day, seg_sign in segments:
        if start_day > day:
            break
        sign = seg_sign
    return sign


def _scan_sade_sati_and_double_transit_impl(
    natal_chart: ChartData,
    reference_date: datetime | None,
    years_back: int,
    years_forward: int,
) -> dict:
    """Scan implementation; assumes the natal sidereal mode is already set
    by scan_sade_sati_and_double_transit (which also restores it).

    Ingress-based: Saturn's and Jupiter's sign timelines are built from
    monthly samples bisected to the day, and the periods/windows are
    derived from those timelines. Within any interval between consecutive
    ingresses both planets' signs are fixed, so the aspect condition is
    evaluated once per interval instead of once per day.
    """
    if reference_date is None:
        ref_utc = datetime.now(ZoneInfo("UTC"))
    elif reference_date.tzinfo is None:
        ref_utc = reference_date.replace(tzinfo=ZoneInfo("UTC"))
    else:
        ref_utc = reference_date.astimezone(ZoneInfo("UTC"))

    # JHora offset for longitudes, matching the core.py convention
    # (JHora Lahiri is 56.5318" smaller than standard Lahiri).
    ayan_offset = (56.5318 / 3600.0) if natal_chart.ayanamsa == Ayanamsa.JHORA_LAHIRI else 0.0

    start_date = ref_utc.date() - timedelta(days=years_back * 365)
    total_days = (years_back + years_forward) * 365
    jd_0 = swe.julday(start_date.year, start_date.month, start_date.day, 12.0)

    natal_asc_idx = ZODIAC_SIGNS.index(natal_chart.ascendant.sign)
    natal_moon = next(p for p in natal_chart.planets if p.name == "Moon")
    natal_moon_idx = ZODIAC_SIGNS.index(natal_moon.sign)

    # Sade Sati phase from Saturn's house from the natal Moon:
    # 12th = Rising, 1st = Peak (Janma Shani), 2nd = Setting.
    sade_sati_phase_by_house = {12: "Rising", 1: "Peak", 2: "Setting"}

    sat_timeline = _sign_timeline(swe.SATURN, total_days, jd_0, ayan_offset)
    jup_timeline = _sign_timeline(swe.JUPITER, total_days, jd_0, ayan_offset)

    # --- Sade Sati: one period per Saturn-sign segment in 12th/1st/2nd from Moon ---
    # The phase is a function of Saturn's sign, so adjacent segments never
    # share a phase and no merging across segments is needed.
    sade_sati_periods: list[dict] = []
    for i, (seg_start, sat_idx) in enumerate(sat_timeline):
        sat_house_from_moon = ((sat_idx - natal_moon_idx) % 12) + 1
        phase = sade_sati_phase_by_house.get(sat_house_from_moon)
        if phase is None:
            continue
        seg_end = sat_timeline[i + 1][0] - 1 if i + 1 < len(sat_timeline) else total_days
        sade_sati_periods.append(
            {
                "phase": phase,
                "start": (start_date + timedelta(days=seg_start)).isoformat(),
                "end": (start_date + timedelta(days=seg_end)).isoformat(),
                "saturn_sign": ZODIAC_SIGNS[sat_idx],
            }
        )

    # --- Double transit: evaluate the aspect rule once per interval between ingresses ---
    double_transit_windows: list[dict] = []
    breaks = sorted(
        {d for d, _ in sat_timeline} | {d for d, _ in jup_timeline} | {total_days + 1}
    )
    current_dt: dict | None = None
    for k in range(len(breaks) - 1):
        day = breaks[k]
        interval_end = breaks[k + 1] - 1
        sat_idx = _sign_on_day(sat_timeline, day)
        jup_idx = _sign_on_day(jup_timeline, day)
        houses = _double_transit_houses(sat_idx, jup_idx, natal_asc_idx)
        if not houses:
            if current_dt is not None:
                double_transit_windows.append(current_dt)
                current_dt = None
        elif current_dt is not None and tuple(current_dt["houses"]) == houses:
            current_dt["end"] = (start_date + timedelta(days=interval_end)).isoformat()
        else:
            if current_dt is not None:
                double_transit_windows.append(current_dt)
            current_dt = {
                "houses": list(houses),
                "start": (start_date + timedelta(days=day)).isoformat(),
                "end": (start_date + timedelta(days=interval_end)).isoformat(),
            }
    if current_dt is not None:
        double_transit_windows.append(current_dt)

    return {
        "sade_sati_periods": sade_sati_periods,
        "double_transit_windows": double_transit_windows,
    }



# The 8 kakshyas divide each 30-degree sign into 3°45' arcs, ruled in the
# fixed order Saturn, Jupiter, Mars, Sun, Venus, Mercury, Moon, Lagna
# (mayaastrolib vav.KAKSHYA_LORDS, where the 8th lord is named
# "Ascendant"). A kakshya holds a bindu for a planet when its lord, as an
# Ashtakavarga contributor, places a bindu in that sign in the planet's
# prastara; the 8 kakshya bindus of a sign therefore sum to the planet's
# BAV bindus in that sign. Lagna's kakshya uses the ascendant longitude:
# the Ascendant contributor's sign in the prastara comes from
# asc_longitude.
_KAKSHYA_LORD_DISPLAY = {vav.ASCENDANT: "Lagna"}


def natal_kakshya_table(
    planet_longitudes: dict[str, float],
    bav_by_planet: dict[str, list[int]],
    asc_longitude: float,
) -> dict:
    """Build the natal Ashtakavarga kakshya table for the 7 classical planets.

    Each sign is split into its 8 kakshyas and each planet's BAV bindus in
    that sign are distributed across them using the prastara: a kakshya
    ruled by lord L holds a bindu (1) when contributor L places a bindu
    in that sign for the planet, and 0 otherwise. The contributing
    planets' natal longitudes supply their signs for the prastara, and
    the ascendant longitude supplies the Lagna contributor's sign. This
    mirrors the transit kakshya in calculate_transits and reuses
    ``vav.bhinnashtakavarga_prastara`` and ``vav.kakshya_transit_active``
    instead of reimplementing any bindu rule.

    Parameters:
        planet_longitudes: Natal sidereal longitudes of the 7 classical
            planets (extra bodies are ignored).
        bav_by_planet: The chart's (unreduced) Bhinnashtakavarga bindus
            per planet, 12 cells per planet; used only to cross-check
            that each sign's 8 kakshya bindus sum to the chart BAV.
        asc_longitude: Natal sidereal longitude of the Ascendant (Lagna).

    Returns:
        {planet_name: [{"sign": str,
                        "kakshyas": [{"lord": str, "bindus": int},
                                     ... 8 entries, all lords,
                                     zero counts allowed]}
                       x 12 signs]}

    Raises:
        ValueError: If a classical planet's longitude is missing, or a
            sign's kakshya bindus do not sum to the supplied BAV (which
            means the longitudes and the BAV come from different charts,
            or a reduced/shodhita BAV was passed instead of the plain BAV).
    """
    signs_for_prastara: dict[str, int] = {}
    for planet in vav.ASHTAKAVARGA_PLANETS:
        if planet not in planet_longitudes:
            raise ValueError(f"planet_longitudes is missing {planet!r}")
        signs_for_prastara[planet] = int((planet_longitudes[planet] % 360.0) // 30)
    signs_for_prastara[vav.ASCENDANT] = int((asc_longitude % 360.0) // 30)

    table: dict[str, list[dict]] = {}
    for planet in vav.ASHTAKAVARGA_PLANETS:
        prastara = vav.bhinnashtakavarga_prastara(planet, signs_for_prastara)
        bav_row = bav_by_planet.get(planet) if bav_by_planet else None
        if bav_row is not None and len(bav_row) != 12:
            raise ValueError(f"bav_by_planet[{planet!r}] must have 12 cells, got {len(bav_row)}")
        planet_rows: list[dict] = []
        for sign_idx, sign_name in enumerate(ZODIAC_SIGNS):
            kakshyas: list[dict] = []
            for kak_idx in range(8):
                # Midpoint longitude of this kakshya within the sign; the
                # library maps it back to the kakshya lord and reports
                # whether that lord contributes a bindu in this sign.
                sample_lon = (
                    sign_idx * 30.0
                    + kak_idx * vav.KAKSHYA_WIDTH_DEG
                    + vav.KAKSHYA_WIDTH_DEG / 2.0
                )
                lord, active = vav.kakshya_transit_active(prastara, sample_lon)
                kakshyas.append(
                    {
                        "lord": _KAKSHYA_LORD_DISPLAY.get(lord, lord),
                        "bindus": 1 if active else 0,
                    }
                )
            if bav_row is not None and sum(k["bindus"] for k in kakshyas) != bav_row[sign_idx]:
                raise ValueError(
                    f"kakshya bindus for {planet} in {sign_name} sum to "
                    f"{sum(k['bindus'] for k in kakshyas)} but bav_by_planet has "
                    f"{bav_row[sign_idx]}; pass the unreduced BAV for the same chart"
                )
            planet_rows.append({"sign": sign_name, "kakshyas": kakshyas})
        table[planet] = planet_rows
    return table
