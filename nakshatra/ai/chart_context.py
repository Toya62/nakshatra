"""ChartPromptContract — deep module for formatting deterministic chart truth into AI prompts.

Owns the boundary between raw Swiss Ephemeris ``ChartData`` dicts and the
structured, token-bounded text + compact JSON sent to the LLM.
"""

from __future__ import annotations

from typing import Any

_ZODIAC_SIGNS = [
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
]

_SIGN_LORDS = {
    "Aries": "Mars",
    "Taurus": "Venus",
    "Gemini": "Mercury",
    "Cancer": "Moon",
    "Leo": "Sun",
    "Virgo": "Mercury",
    "Libra": "Venus",
    "Scorpio": "Mars",
    "Sagittarius": "Jupiter",
    "Capricorn": "Saturn",
    "Aquarius": "Saturn",
    "Pisces": "Jupiter",
}


def clean_node_name(name: str | None) -> str:
    """Display name for a dasha lord ('North Node' -> 'Rahu')."""
    if not name:
        return "Unknown"
    if name == "North Node":
        return "Rahu"
    if name == "South Node":
        return "Ketu"
    return name


def format_muhurtha_lines(muh: dict[str, Any], reference: str) -> list[str]:
    """Render a MuhurthaReport dict as bounded summary lines."""
    lines = [f"- Muhurtha (Timing, reference moment: {reference}):"]
    sunrise = muh.get("sunrise_time")
    sunset = muh.get("sunset_time")
    if sunrise is None and sunset is None:
        lines.append(
            "  • No sunrise/sunset on this day at this place (polar day/night); "
            "muhurtha windows are unavailable — do not invent times."
        )
        return lines
    if sunrise:
        lines.append(f"  • Sunrise {sunrise} | Sunset {sunset or '—'}")
    hora = muh.get("current_hora") or {}
    if isinstance(hora, dict) and hora.get("ruling_planet"):
        lines.append(
            f"  • Current Hora: {hora.get('ruling_planet')} Hora "
            f"({hora.get('start_time')} - {hora.get('end_time')}) [{hora.get('nature')}]"
        )
    chog = muh.get("current_choghadiya") or {}
    if isinstance(chog, dict) and chog.get("name"):
        lines.append(
            f"  • Current Choghadiya: {chog.get('name')} ({chog.get('ruler')}, "
            f"{chog.get('start_time')} - {chog.get('end_time')}) "
            f"[{chog.get('nature')} | Score: {chog.get('score')}]"
        )
    rahu_kalam = muh.get("rahu_kalam") or {}
    if isinstance(rahu_kalam, dict) and rahu_kalam.get("start_time"):
        active = " [ACTIVE NOW — avoid new beginnings]" if rahu_kalam.get("is_active") else ""
        lines.append(
            f"  • Rahu Kalam [AVOID]: {rahu_kalam.get('start_time')} - "
            f"{rahu_kalam.get('end_time')}{active}"
        )
    abhijit = muh.get("abhijit_muhurtha") or {}
    if isinstance(abhijit, dict) and abhijit.get("start_time"):
        active = " [ACTIVE NOW]" if abhijit.get("is_active") else ""
        lines.append(
            f"  • Abhijit Muhurtha: {abhijit.get('start_time')} - "
            f"{abhijit.get('end_time')}{active}"
        )
    score = muh.get("muhurtha_score")
    verdict = muh.get("verdict")
    if score is not None or verdict:
        lines.append(f"  • Muhurtha Score: {score}/100 — {verdict or ''}".rstrip(" —"))
    return lines


def compact_birth_context(chart: dict[str, Any]) -> dict[str, Any]:
    """Prune massive raw subtrees (e.g. 120kb dasha tree, 16 vargas) to prevent prompt overflow."""
    excluded = {
        "dashas",
        "vargas",
        "aspects",
        "vedic_aspects",
        "predictions",
        "transits",
        "shadbala",
        "ashtakavarga",
        "upagrahas",
        "remedies",
    }
    compact: dict[str, Any] = {k: v for k, v in chart.items() if k not in excluded}
    if "dashas" in chart and isinstance(chart["dashas"], dict):
        compact["current_dasha"] = {
            "current_md": chart["dashas"].get("current_md"),
            "current_ad": chart["dashas"].get("current_ad"),
            "current_pd": chart["dashas"].get("current_pd"),
        }
    return compact


def format_chart_contract(
    chart: dict[str, Any], include_muhurtha: bool = False
) -> str:
    """Format full deterministic Chart Contract (D1, D9+Vargas, Shadbala, BAV/SAV, Dashas, Yogas, Transits)."""
    lines: list[str] = []

    bdata = chart.get("birth_data")
    if isinstance(bdata, dict) and bdata.get("year"):
        lines.append(
            f"### SEEKER BIRTH DETAILS (GROUND TRUTH):\n"
            f"- Birth Date & Time: {bdata.get('year'):04d}-{bdata.get('month', 1):02d}-{bdata.get('day', 1):02d} "
            f"{bdata.get('hour', 0):02d}:{bdata.get('minute', 0):02d} ({bdata.get('timezone', 'UTC')})\n"
            f"- Coordinates: Lat {bdata.get('latitude', 0):.2f}°, Lon {bdata.get('longitude', 0):.2f}°"
        )

    asc = chart.get("ascendant")
    lagna_sign: str | None = None
    if isinstance(asc, dict):
        lagna_sign = asc.get("sign")
        deg = asc.get("degree_in_sign", 0)
        lines.append(
            f"- Lagna (Ascendant): {lagna_sign} at {deg:.2f}° "
            f"(Nakshatra: {asc.get('nakshatra')} Pada {asc.get('pada')}, Lord: {asc.get('nakshatra_lord')})"
        )
    elif isinstance(asc, str):
        lagna_sign = asc
        lines.append(f"- Lagna (Ascendant): {asc}")

    if lagna_sign and lagna_sign in _ZODIAC_SIGNS:
        lagna_idx = _ZODIAC_SIGNS.index(lagna_sign)
        house_lord_parts: list[str] = []
        for h in range(1, 13):
            s_idx = (lagna_idx + h - 1) % 12
            h_sign = _ZODIAC_SIGNS[s_idx]
            h_lord = _SIGN_LORDS[h_sign]
            house_lord_parts.append(f"H{h} ({h_sign}) lord: {h_lord}")
        lines.append("- Exact House Rulerships (Bhaveshas): " + " | ".join(house_lord_parts))

        h1_sign = _ZODIAC_SIGNS[lagna_idx]
        h6_sign = _ZODIAC_SIGNS[(lagna_idx + 5) % 12]
        h8_sign = _ZODIAC_SIGNS[(lagna_idx + 7) % 12]
        lines.append(
            f"- Vitality & Health Signposts: Tanu Bhava (1st House - Constitution/Immunity): {h1_sign} (Lord: {_SIGN_LORDS[h1_sign]}) | "
            f"Roga Bhava (6th House - Acute Ailments/Agni): {h6_sign} (Lord: {_SIGN_LORDS[h6_sign]}) | "
            f"Ayur Bhava (8th House - Longevity/Chronic Vulnerabilities): {h8_sign} (Lord: {_SIGN_LORDS[h8_sign]})"
        )

    planets = chart.get("planets")
    all_bodies: list[dict[str, Any]] = []
    if isinstance(planets, list):
        rahu = chart.get("rahu")
        ketu = chart.get("ketu")
        all_bodies = [p for p in planets if isinstance(p, dict)]
        if isinstance(rahu, dict):
            all_bodies.append(rahu)
        if isinstance(ketu, dict):
            all_bodies.append(ketu)

        if all_bodies:
            lines.append("- Natal Planetary Placements (Grahas in Bhavas):")
            for p in all_bodies:
                retro = " (Retrograde)" if p.get("retrograde") else ""
                deg_val = p.get("degree_in_sign", 0)
                dignity_val = p.get("dignity")
                dignity_str = f" [{str(dignity_val).capitalize()}]" if dignity_val else ""
                lines.append(
                    f"  • {p.get('name')}: House {p.get('house')} in {p.get('sign')} "
                    f"({deg_val:.2f}° {p.get('nakshatra')} Pada {p.get('pada')}){retro}{dignity_str}"
                )

            if lagna_sign:
                lagna_lord_name = _SIGN_LORDS.get(lagna_sign)
                lagna_lord_body = next(
                    (b for b in all_bodies if b.get("name") == lagna_lord_name), None
                )
                if lagna_lord_body:
                    ll_retro = " (Retrograde)" if lagna_lord_body.get("retrograde") else ""
                    ll_deg = lagna_lord_body.get("degree_in_sign", 0)
                    lines.append(
                        f"- Lagna Lord Placement: {lagna_lord_name} sits in House {lagna_lord_body.get('house')} "
                        f"in {lagna_lord_body.get('sign')} ({ll_deg:.2f}° {lagna_lord_body.get('nakshatra')}){ll_retro}"
                    )

            traditional_7 = [
                b
                for b in planets
                if isinstance(b, dict)
                and b.get("name")
                in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
            ]
            if len(traditional_7) == 7:
                sorted_by_deg = sorted(
                    traditional_7,
                    key=lambda b: float(b.get("degree_in_sign", 0)),
                    reverse=True,
                )
                ak, amk, dk = sorted_by_deg[0], sorted_by_deg[1], sorted_by_deg[6]
                lines.append(
                    f"- Jaimini Chara Karakas: Atmakaraka (Soul): {ak.get('name')} ({ak.get('degree_in_sign', 0):.2f}°), "
                    f"Amatyakaraka (Career/Action): {amk.get('name')} ({amk.get('degree_in_sign', 0):.2f}°), "
                    f"Darakaraka (Spouse/Partnership): {dk.get('name')} ({dk.get('degree_in_sign', 0):.2f}°)"
                )

            sun_body = next((b for b in all_bodies if b.get("name") == "Sun"), None)
            sat_body = next((b for b in all_bodies if b.get("name") == "Saturn"), None)
            if sun_body and sat_body:
                lines.append(
                    f"- Vitality & Longevity Karakas: Sun (Prana/Vitality): House {sun_body.get('house')} in {sun_body.get('sign')} | "
                    f"Saturn (Ayushkaraka/Longevity): House {sat_body.get('house')} in {sat_body.get('sign')}"
                )

        moon_body = next(
            (b for b in planets if isinstance(b, dict) and b.get("name") == "Moon"), None
        )
        if moon_body:
            lines.append(
                f"- Natal Moon (Janma Rashi & Nakshatra): {moon_body.get('sign')} "
                f"in {moon_body.get('nakshatra')} Pada {moon_body.get('pada')} "
                f"(Lord: {moon_body.get('nakshatra_lord')})"
            )

    # Divisional Charts (Vargas): D9 Navamsha, D10 Dashamsha + D2/D3/D7/D12/D30
    vargas = chart.get("vargas")
    if isinstance(vargas, dict):
        d1_signs: dict[str, str] = {}
        if isinstance(planets, list):
            for p in planets:
                if isinstance(p, dict) and p.get("name") and p.get("sign"):
                    d1_signs[str(p["name"])] = str(p["sign"])

        order = [
            "Ascendant",
            "Sun",
            "Moon",
            "Mars",
            "Mercury",
            "Jupiter",
            "Venus",
            "Saturn",
            "North Node",
            "South Node",
        ]

        def _varga_line(v_key: str, label: str, include_vargottama: bool = False) -> str | None:
            v_data = vargas.get(v_key)
            if not isinstance(v_data, dict):
                return None
            parts: list[str] = []
            for name in order[1:]:
                sign = v_data.get(name)
                if sign:
                    disp = clean_node_name(name) if name in ("North Node", "South Node") else name
                    parts.append(f"{disp} {sign}")
            if not parts:
                return None
            asc_sign = v_data.get("Ascendant")
            line = f"- {label}: "
            if asc_sign:
                line += f"Lagna {asc_sign}; "
            line += ", ".join(parts)
            if include_vargottama and d1_signs:
                vargottama = [
                    clean_node_name(n) if n in ("North Node", "South Node") else n
                    for n in order[1:]
                    if d1_signs.get(n) and d1_signs.get(n) == v_data.get(n)
                ]
                if vargottama:
                    line += f" [Vargottama (same sign in D1 and D9): {', '.join(vargottama)}]"
            return line

        d9_line = _varga_line("D9", "Navamsha (D9)", include_vargottama=True)
        if d9_line:
            lines.append(d9_line)

        d10_line = _varga_line("D10", "Dashamsha (D10)")
        if d10_line:
            d10_chart = chart.get("d10_chart")
            if isinstance(d10_chart, dict):
                d10_asc = (d10_chart.get("ascendant") or {}).get("sign")
                d10_planets = d10_chart.get("planets") or {}
                if d10_asc and isinstance(d10_planets, dict) and d10_planets:
                    d10_parts = []
                    for name in order[1:]:
                        entry = d10_planets.get(name)
                        if isinstance(entry, dict) and entry.get("sign"):
                            disp = clean_node_name(name)
                            d10_parts.append(f"{disp} {entry['sign']} (H{entry.get('house')})")
                    if d10_parts:
                        d10_line = f"- Dashamsha (D10): Lagna {d10_asc}; " + ", ".join(d10_parts)
            lines.append(d10_line)

        for v_key, v_label in (
            ("D2", "Hora (D2 - Wealth)"),
            ("D3", "Drekkana (D3 - Siblings/Courage)"),
            ("D7", "Saptamsha (D7 - Progeny/Creativity)"),
            ("D12", "Dwadashamsha (D12 - Parents/Lineage)"),
            ("D30", "Trimshamsha (D30 - Arishta/Resilience)"),
        ):
            v_line = _varga_line(v_key, v_label)
            if v_line:
                lines.append(v_line)

    # Shadbala (Six-Fold Planetary Strength)
    shadbala = chart.get("shadbala")
    if isinstance(shadbala, dict) and shadbala:
        sb_parts: list[str] = []
        for pname, pdata in shadbala.items():
            if isinstance(pdata, dict):
                total = pdata.get("total_rupas") or pdata.get("rupas") or pdata.get("total")
                ratio = pdata.get("strength_ratio") or pdata.get("percentage")
                if total is not None:
                    extra = f" ({ratio}%)" if ratio is not None else ""
                    sb_parts.append(f"{pname}: {total}{extra}")
            elif isinstance(pdata, (int, float)):
                sb_parts.append(f"{pname}: {pdata}")
        if sb_parts:
            lines.append("- Shadbala (Planetary Strength): " + " | ".join(sb_parts))

    # Ashtakavarga: SAV by house + Bhinnashtakavarga (BAV) per planet
    av = chart.get("ashtakavarga")
    if isinstance(av, dict):
        sav = av.get("sarvashtakavarga")
        if isinstance(sav, list) and len(sav) == 12:
            if lagna_sign and lagna_sign in _ZODIAC_SIGNS:
                lagna_idx = _ZODIAC_SIGNS.index(lagna_sign)
                house_scores = [
                    (h, _ZODIAC_SIGNS[(lagna_idx + h - 1) % 12], sav[(lagna_idx + h - 1) % 12])
                    for h in range(1, 13)
                ]
                strong = [f"House {h} ({sign}: {pts})" for h, sign, pts in house_scores if pts >= 30]
                moderate = [f"House {h} ({sign}: {pts})" for h, sign, pts in house_scores if 25 <= pts < 30]
                sensitive = [f"House {h} ({sign}: {pts})" for h, sign, pts in house_scores if pts < 25]

                lines.append("- Sarvashtakavarga (SAV Points by House from Lagna):")
                if strong:
                    lines.append(f"  • High Strength Houses (SAV >= 30 bindus): {', '.join(strong)}")
                if moderate:
                    lines.append(f"  • Moderate Strength Houses (SAV 25-29 bindus): {', '.join(moderate)}")
                if sensitive:
                    lines.append(f"  • Sensitive Effort Houses (SAV < 25 bindus): {', '.join(sensitive)}")
                lines.append(
                    "  [SAV DIRECTIVE: Do NOT recite all 12 signs or scores in a raw list. Mention only the specific house relevant to the query; >28 bindus = natural strength and endurance, <28 bindus = requires conscious focus.]"
                )
            else:
                sav_items = [f"{_ZODIAC_SIGNS[i]}: {sav[i]}" for i in range(12)]
                lines.append("- Calculated Sarvashtakavarga (SAV Points per Sign): " + ", ".join(sav_items))

        bav = av.get("bhinnashtakavarga")
        if isinstance(bav, dict) and bav:
            bav_parts: list[str] = []
            for pl_name, scores in bav.items():
                if isinstance(scores, list) and len(scores) == 12:
                    natal_body = next((b for b in all_bodies if b.get("name") == pl_name), None)
                    natal_sign = natal_body.get("sign") if natal_body else None
                    if natal_sign in _ZODIAC_SIGNS:
                        pts = scores[_ZODIAC_SIGNS.index(natal_sign)]
                        bav_parts.append(f"{pl_name} in {natal_sign}: {pts}/8 (total {sum(scores)})")
                    else:
                        bav_parts.append(f"{pl_name} total {sum(scores)}")
            if bav_parts:
                lines.append("- Bhinnashtakavarga (BAV Bindus): " + " | ".join(bav_parts))

    # Transits & 30-day window
    transits = chart.get("transits")
    if isinstance(transits, dict):
        t_time = transits.get("transit_time", "Active")
        lines.append(f"- Astronomical Planetary Transits (Gochara as of {t_time}):")
        for tp in transits.get("planets") or []:
            if isinstance(tp, dict):
                fav = " [Auspicious from Moon]" if tp.get("is_favorable_gochar") else ""
                bav_str = f", BAV: {tp.get('bav_bindus')}" if tp.get("bav_bindus") is not None else ""
                sav_str = f", SAV: {tp.get('sav_bindus')}" if tp.get("sav_bindus") is not None else ""
                retro = " (Retrograde)" if tp.get("retrograde") else ""
                lines.append(
                    f"  • Transit {tp.get('name')}: {tp.get('sign')} ({tp.get('degree_in_sign', 0):.2f}° {tp.get('nakshatra')}){retro} "
                    f"-> House {tp.get('house_from_lagna')} from Lagna, House {tp.get('house_from_moon')} from Moon"
                    f"{sav_str}{bav_str}{fav}"
                )
        sade_sati = transits.get("sade_sati") or {}
        if sade_sati.get("is_active"):
            lines.append(f"  • Saturn Sade Sati: ACTIVE ({sade_sati.get('phase')})")
        elif sade_sati.get("is_ashtama_shani"):
            lines.append("  • Saturn Ashtama Shani: ACTIVE (8th from Moon)")
        elif sade_sati.get("is_kantaka_shani"):
            lines.append("  • Saturn Kantaka Shani: ACTIVE (4th/10th from Moon)")

        double_tr = transits.get("double_transit_houses") or []
        if double_tr:
            lines.append(
                f"  • Double Transit Focus (Jupiter + Saturn jointly influencing Bhavas): Houses {', '.join(map(str, double_tr))}"
            )

        tr_win = transits.get("window") or chart.get("transit_window")
        if isinstance(tr_win, dict):
            w_events = tr_win.get("events") or []
            if w_events:
                e_lines = [
                    f"{e.get('date')}: {e.get('description')}"
                    for e in w_events[:6]
                    if isinstance(e, dict) and e.get("description")
                ]
                lines.append(
                    f"  • Upcoming Monthly Transit Triggers ({tr_win.get('days_scanned', 30)} Days):\n    - "
                    + "\n    - ".join(e_lines)
                )
            c_periods = tr_win.get("chandrashtama_periods") or []
            if c_periods:
                c_strs = [
                    f"{cp.get('start_date')} to {cp.get('end_date')}"
                    for cp in c_periods
                    if isinstance(cp, dict)
                ]
                lines.append(
                    f"  • Chandrashtama Sensitive Windows (Moon in 8th from Natal Moon): {'; '.join(c_strs)}"
                )

    # Full Vimshottari Dasha Tree
    dashas = chart.get("dashas")
    if isinstance(dashas, dict):
        curr_md = dashas.get("current_md") or {}
        curr_ad = dashas.get("current_ad") or {}
        curr_pd = dashas.get("current_pd") or {}

        md_lord = clean_node_name(curr_md.get("lord"))
        ad_lord = clean_node_name(curr_ad.get("lord"))
        pd_lord = clean_node_name(curr_pd.get("lord"))

        md_s, md_e = (curr_md.get("start") or "")[:10], (curr_md.get("end") or "")[:10]
        ad_s, ad_e = (curr_ad.get("start") or "")[:10], (curr_ad.get("end") or "")[:10]
        pd_s, pd_e = (curr_pd.get("start") or "")[:10], (curr_pd.get("end") or "")[:10]

        lines.append("- Operating Vimshottari Dasha Hierarchy (Deterministic Timing Ground Truth):")
        lines.append(f"  • Current Mahadasha: [{md_lord}] from {md_s} to {md_e}")
        lines.append(f"  • Current Antardasha: [{ad_lord}] from {ad_s} to {ad_e} [ACTIVE NOW]")
        lines.append(f"  • Current Pratyantardasha: [{pd_lord}] from {pd_s} to {pd_e} [ACTIVE NOW]")

        all_mds = dashas.get("mahadashas") or []
        if all_mds:
            birth_date_str = ""
            if isinstance(bdata, dict) and bdata.get("year"):
                birth_date_str = f"{bdata.get('year'):04d}-{bdata.get('month', 1):02d}-{bdata.get('day', 1):02d}"
            md_lines = []
            for md in all_mds:
                if not isinstance(md, dict):
                    continue
                lord = clean_node_name(md.get("lord"))
                s_date = (md.get("start") or "")[:10]
                e_date = (md.get("end") or "")[:10]
                tag = " [CURRENT]" if lord == md_lord else ""
                if birth_date_str and s_date <= birth_date_str <= e_date:
                    tag += " [IN EFFECT AT BIRTH]"
                md_lines.append(f"{lord}: {s_date} to {e_date}{tag}")
            if md_lines:
                lines.append("  • Full Mahadasha Timeline (Vimshottari, past + future):\n    - " + "\n    - ".join(md_lines))

        for md in all_mds:
            if isinstance(md, dict) and clean_node_name(md.get("lord")) == md_lord:
                ad_subs = md.get("subs") or []
                if ad_subs:
                    ad_lines = []
                    for ad in ad_subs:
                        s_date = (ad.get("start") or "")[:10]
                        e_date = (ad.get("end") or "")[:10]
                        lord_name = clean_node_name(ad.get("lord"))
                        tag = " [ACTIVE NOW]" if (lord_name == ad_lord and s_date == ad_s) else ""
                        ad_lines.append(f"{md_lord}/{lord_name}: {s_date} to {e_date}{tag}")
                    lines.append(f"  • Full Antardasha Timeline ({md_lord} Mahadasha):\n    - " + "\n    - ".join(ad_lines))

                for ad in ad_subs:
                    if clean_node_name(ad.get("lord")) == ad_lord and (ad.get("start") or "")[:10] == ad_s:
                        pd_subs = ad.get("subs") or []
                        if pd_subs:
                            pd_lines = [
                                f"{md_lord}/{ad_lord}/{clean_node_name(pd.get('lord'))}: "
                                f"{(pd.get('start') or '')[:10]} to {(pd.get('end') or '')[:10]}"
                                + (" [ACTIVE NOW]" if (clean_node_name(pd.get("lord")) == pd_lord and (pd.get("start") or "")[:10] == pd_s) else "")
                                for pd in pd_subs
                            ]
                            lines.append(f"  • Active Pratyantardasha Micro-Windows ({md_lord}/{ad_lord}):\n    - " + "\n    - ".join(pd_lines))
                        break
                break

    # Parashari Graha Drishti
    v_aspects = chart.get("vedic_aspects")
    if isinstance(v_aspects, list) and v_aspects:
        aspects_by_house: dict[int, list[str]] = {}
        for va in v_aspects:
            if isinstance(va, dict) and va.get("target_house") and va.get("planet"):
                aspects_by_house.setdefault(int(va["target_house"]), []).append(
                    f"{va['planet']} ({va.get('aspect_type')})"
                )
        if aspects_by_house:
            asp_strs = [f"House {h}: aspected by {', '.join(aspects_by_house[h])}" for h in sorted(aspects_by_house)]
            lines.append("- Graha Drishti (Classical House Aspects Received):\n  • " + "\n  • ".join(asp_strs))

    # Full Yoga List (uncapped)
    yogas = chart.get("yogas")
    if isinstance(yogas, list):
        yoga_strs = [
            f"{y['name']} ({y.get('category', 'Yoga')})" if y.get("category") else str(y["name"])
            for y in yogas
            if isinstance(y, dict) and y.get("name")
        ]
        if yoga_strs:
            lines.append(f"- Active Yogas ({len(yoga_strs)} total): {', '.join(yoga_strs)}")

    # Upagrahas & Special Lagnas
    upagrahas = chart.get("upagrahas")
    if isinstance(upagrahas, list) and upagrahas:
        ug_strs = [
            f"{u.get('name')}: {u.get('sign')} (H{u.get('house')})"
            for u in upagrahas
            if isinstance(u, dict) and u.get("name")
        ]
        if ug_strs:
            lines.append("- Upagrahas: " + ", ".join(ug_strs))

    # Compatibility & Kuja Dosha
    kuja = chart.get("kuja_dosha")
    compat = chart.get("compatibility")
    if not isinstance(kuja, dict) and isinstance(compat, dict):
        kuja = compat.get("kuja_dosha")
    ashtakoota = chart.get("ashtakoota")
    if not isinstance(ashtakoota, dict) and isinstance(compat, dict):
        ashtakoota = compat.get("ashtakoota")
    lines.append("- Compatibility & Kuja Dosha (Marriage Matching Ground Truth):")
    if isinstance(kuja, dict) and kuja:
        status = "Manglik" if kuja.get("is_manglik") else "Non-Manglik"
        severity = kuja.get("severity") or "None"
        score = kuja.get("score")
        score_str = f", score {score}" if score is not None else ""
        afflicted: list[str] = []
        for ref, key in (("Lagna", "afflicted_houses_lagna"), ("Moon", "afflicted_houses_moon"), ("Venus", "afflicted_houses_venus")):
            houses = kuja.get(key) or []
            if houses:
                afflicted.append(f"Mars in {', '.join(str(h) for h in houses)} from {ref}")
        afflicted_str = f"; afflicted: {'; '.join(afflicted)}" if afflicted else "; Mars in no Manglik house"
        cancellations = kuja.get("cancellations") or []
        cancel_str = (
            f"; cancellations: {'; '.join(str(c) for c in cancellations)}"
            + (" (dosha cancelled)" if kuja.get("is_cancelled") else "")
            if cancellations
            else ""
        )
        lines.append(f"  • Kuja Dosha: {status} — severity {severity}{score_str}{afflicted_str}{cancel_str}")
    else:
        lines.append("  • Kuja Dosha: not evaluated in the chart context provided; do not assume Manglik status.")
    if isinstance(ashtakoota, dict) and ashtakoota.get("total_score") is not None:
        total = ashtakoota.get("total_score")
        pct = ashtakoota.get("percentage")
        verdict = ashtakoota.get("verdict") or ""
        pct_str = f" ({pct}%)" if pct is not None else ""
        verdict_str = f" — {verdict}" if verdict else ""
        lines.append(f"  • Ashtakoota: {total}/36{pct_str}{verdict_str}")
    else:
        lines.append("  • Ashtakoota: no partner chart provided — no compatibility score calculated; do not invent one.")

    # Predictions & Remedies
    predictions = chart.get("predictions")
    if isinstance(predictions, dict):
        lines.append("- Classical Hierarchical Predictions (Deterministic Engine Ground Truth):")
        for dom_key, pred in predictions.items():
            if isinstance(pred, dict):
                dom_label = str(pred.get("domain", dom_key)).upper()
                lines.append(
                    f"  • {dom_label} [{pred.get('promise_tier', 'Evaluated')}]: {pred.get('key_verdict', '')}\n"
                    f"    - Natal Promise: {pred.get('promise_summary', '')}\n"
                    f"    - Dasha Trigger: {pred.get('dasha_timing', '')}\n"
                    f"    - Active Transits: {', '.join(pred.get('active_transits', []))}\n"
                    f"    - Active Yogas: {', '.join(pred.get('active_yogas', [])) or 'Standard classical influence'}"
                )

    remedies = chart.get("remedies")
    if isinstance(remedies, dict):
        afflicted_planets = remedies.get("afflicted_planets") or []
        if afflicted_planets:
            lines.append("- Classical Lal Kitab 108 Upayas & Inviolable Precautions (Ground Truth):")
            for p_rem in afflicted_planets[:4]:
                if isinstance(p_rem, dict):
                    lk = p_rem.get("lal_kitab") or {}
                    forb = lk.get("forbidden_actions") or []
                    lines.append(
                        f"  • {p_rem.get('planet', '')} in House {p_rem.get('house', '')} [{str(p_rem.get('severity', 'mild')).upper()} AFFLICTION]:\n"
                        f"    - 43-Day Daytime Upaya: {lk.get('symbolic_action') or lk.get('household_remedy', '')}\n"
                        f"    - Creature / Household Seva: {lk.get('creature_service') or lk.get('household_remedy', '')}\n"
                        f"    - Inviolable Savdhani (Strict Precaution): {'; '.join(forb[:2]) if forb else 'Maintain clean ethical conduct'}"
                    )

    if include_muhurtha:
        muh = chart.get("muhurtha")
        if isinstance(muh, dict) and muh:
            reference = str(muh.get("timestamp") or "")
            if muh.get("timezone"):
                reference += f" ({muh.get('timezone')})"
            if muh.get("latitude") is not None and muh.get("longitude") is not None:
                reference += f", at birth place ({muh.get('latitude'):.2f}, {muh.get('longitude'):.2f})"
            lines.extend(format_muhurtha_lines(muh, reference or "query moment"))
        elif isinstance(bdata, dict) and bdata.get("year"):
            tz_name = str(bdata.get("timezone") or "UTC")
            lat = float(bdata.get("latitude") or 0)
            lon = float(bdata.get("longitude") or 0)
            try:
                from datetime import datetime as _dt
                from zoneinfo import ZoneInfo as _ZoneInfo

                from nakshatra.muhurtha import calculate_muhurtha

                now_local = _dt.now(_ZoneInfo(tz_name))
                report = calculate_muhurtha(now_local, lat, lon, tz_name)
                reference = f"{report.timestamp} ({report.timezone}), at birth place ({lat:.2f}, {lon:.2f})"
                lines.extend(format_muhurtha_lines(report.model_dump(), reference))
            except Exception as exc:
                lines.append(
                    f"- Muhurtha (Timing): could not be calculated for the query moment at the birth place ({exc}); "
                    "do not invent hora, choghadiya, or Rahu Kalam times."
                )
        else:
            lines.append("- Muhurtha (Timing): no birth place/time in the chart context, so no muhurtha could be calculated; do not invent times.")

    return "\n".join(lines)
