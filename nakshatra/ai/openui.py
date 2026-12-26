"""OpenUI Lang prompt specifications and deterministic fallback generator.

Keeps OpenUI Generative UI instructions and fallback serialization behind a
small, testable seam separate from core RAG synthesis.
"""

from __future__ import annotations

import json
import re
from typing import Any, Literal

from nakshatra.ai.retrieval import SearchResult

UiMode = Literal["markdown", "openui"]

OPENUI_SYNTAX_SPEC = """
=== OPENUI LANG OUTPUT MODE ===
You MUST respond ONLY in valid OpenUI Lang (no markdown prose outside statements, no code fences).
Every line defines a statement: `identifier = ComponentName(arg1, arg2, ...)` using positional arguments matching the component schemas below.
The root statement MUST be `root = VedicReading(title, summary, lineageNote, [sections...])`.

Components (positional arguments in exact order; pass null for omitted optional args):
1. VedicReading(title: string, summary: string, lineageNote: string?, sections: array<ref>)
2. SectionBlock(heading: string, prose: string, items: array<ref>?)
3. GrahaCard(planet: string, sign: string, house: number, degree: string?, dignity: "exalted"|"own"|"moolatrikona"|"friend"|"neutral"|"enemy"|"debilitated"?, nakshatra: string?, retrograde: boolean?, note: string)
4. DashaTimeline(mahadasha: string, antardasha: string?, startDate: string, endDate: string, progressPercent: number?, interpretation: string)
5. YogaBadge(name: string, category: string, status: "auspicious"|"challenging"|"mixed"?, source: string?, effect: string)
6. RemedyCard(title: string, category: string, mantra: string?, timing: string?, instruction: string)
7. ScoreMeter(label: string, score: number, maxScore: number, verdict: string?)
8. FollowUpChip(question: string)

Rules:
- Start immediately with `root = VedicReading(...)` and define all referenced identifiers (`s1`, `g1`, etc.).
- Escape double quotes inside strings as `\\"`. Keep strings single-line or use `\\n` for line breaks.
- Ground every GrahaCard, DashaTimeline, and YogaBadge strictly in the provided chart context and numbered References. Do NOT emit inline ScriptureQuote blocks; cite references inline with `[n]` markers instead (compact citation pills are rendered automatically below the reading).
- Voice & Depth (CRITICAL): Speak like an experienced, empathetic human Jyotishi sitting across from the seeker, not a terse form-filler. Make `VedicReading.summary` a warm, clear 2–3 sentence personal takeaway. Make every `SectionBlock.prose` 3–5 rich, flowing sentences explaining how the D1 placement, D9 Navamsha, active Dasha, and current Gochar connect to real-life lived experience, inner psychology, and practical action. Do NOT include `###` markdown hashes in `SectionBlock` headings. Do not use em dashes, smart quotes, emojis, or decorative symbols in any text field.
- Include 1-3 `FollowUpChip` items at the end of `root`'s sections array. Every `FollowUpChip` question must be a complete, non-empty sentence.
- Never pass an empty string as an argument. Use `null` for optional fields you do not know, and omit optional arguments when they do not apply. Never leave `category`, `note`, `source`, or `question` blank.
- When a sentence describes a transit (Gochar), say `transit` or `transits` explicitly so it is read as a transit and not as a natal placement.
- Always finish the program: define every identifier you reference and close every parenthesis.
"""


def get_openui_instructions(language: str = "en") -> str:
    """Return OpenUI Lang output specification with language-appropriate guidance."""
    is_ne = (language or "en").lower().strip() in ("ne", "nepali", "nep")
    if is_ne:
        return (
            OPENUI_SYNTAX_SPEC
            + "\nLanguage rule: Write all user-facing strings (title, summary, headings, prose, notes, remedies, follow-up questions) in natural classical Nepali (Devanagari script).\n"
            + 'Example:\n'
            + 'root = VedicReading("कुण्डली विश्लेषण", "दशम भावमा सूर्यको स्थिति कर्म र नेतृत्वका लागि शुभ छ।", "निरयण लाहिरी · Swiss Ephemeris", [s1, f1])\n'
            + 's1 = SectionBlock("मुख्य ग्रह स्थिति", "दशम भावमा सूर्य स्वगृही भई दिगबली प्रभाव दिन्छन्।", [g1])\n'
            + 'g1 = GrahaCard("सूर्य (Sun)", "सिंह (Leo)", 10, "14.32°", "own", "मघा पाद २", false, "राजकीय सम्मान, नेतृत्व र कर्म सिद्धि प्रदान गर्दछ [1]।")\n'
            + 'f1 = FollowUpChip("वर्तमान महादशाले करियरमा कस्तो फल दिन्छ?")\n'
        )
    return (
        OPENUI_SYNTAX_SPEC
        + "\nLanguage rule: Write all user-facing strings in clear, authoritative English.\n"
        + "Example:\n"
        + 'root = VedicReading("Career & Tenth House Analysis", "A dignified Sun in the 10th house anchors authority and purposeful action.", "Sidereal Lahiri · Swiss Ephemeris", [s1, f1])\n'
        + 's1 = SectionBlock("Planetary Foundations", "The 10th house placement of Surya grants directional strength (Digbala).", [g1])\n'
        + 'g1 = GrahaCard("Sun", "Leo", 10, "14.32 deg", "own", "Magha Pada 2", false, "Confers leadership, recognition, and steady professional rise [1].")\n'
        + 'f1 = FollowUpChip("How does my current Mahadasha activate this 10th house Sun?")\n'
    )


def _q(val: Any) -> str:
    """Serialize a Python value as an OpenUI Lang literal."""
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    text = str(val).replace("\r\n", " ").replace("\n", " ").strip()
    return json.dumps(text, ensure_ascii=False)


_STRING_LITERAL_RE = re.compile(r'"((?:\\.|[^"\\])*)"')


def strip_openui_fences(text: str) -> str:
    """Strip optional ```openui ... ``` markdown code fences."""
    trimmed = (text or "").strip()
    fence = re.match(r"^```(?:openui|openui-lang)?\s*\n([\s\S]*?)(?:\n```)?$", trimmed)
    if fence:
        return fence.group(1).strip()
    return trimmed


def is_valid_openui_program(text: str) -> bool:
    """Check that text is a syntactically plausible OpenUI Lang program rooted at VedicReading."""
    cleaned = strip_openui_fences(text)
    if not re.search(r"^\s*root\s*=\s*VedicReading\s*\(", cleaned, re.MULTILINE):
        return False
    no_strings = _STRING_LITERAL_RE.sub('""', cleaned)
    depth = 0
    for ch in no_strings:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def extract_openui_text(program: str) -> str | None:
    """Extract human-readable text from OpenUI string literals for validation.

    Returns None if the program is malformed or contains no extractable text.
    """
    cleaned = strip_openui_fences(program)
    if not is_valid_openui_program(cleaned):
        return None
    statement_re = re.compile(r"^\s*\w+\s*=\s*(\w+)\s*\(")
    parts: list[str] = []
    for line in cleaned.splitlines():
        match_stmt = statement_re.match(line)
        component = match_stmt.group(1) if match_stmt else ""
        if component == "FollowUpChip":
            # Suggested follow-up questions are not chart claims.
            continue
        for pos, match in enumerate(_STRING_LITERAL_RE.finditer(line)):
            if component == "YogaBadge" and pos == 1:
                # The category label ("Raja Yoga", "Dosha") classifies the
                # badge; it is not a claim that the yoga is present.
                continue
            raw_literal = f'"{match.group(1)}"'
            try:
                decoded = json.loads(raw_literal)
            except json.JSONDecodeError:
                decoded = match.group(1).replace('\\"', '"').replace("\\n", "\n")
            val = str(decoded).strip()
            if not val:
                continue
            if val[-1] not in ".!?।":
                val = f"{val}."
            parts.append(val)
    if not parts:
        return None
    return "\n".join(parts)


def strip_dropped_citations_from_openui(program: str, dropped_numbers: list[int]) -> str:
    """Remove dropped [n] citation markers only inside OpenUI string literals."""
    if not dropped_numbers:
        return program
    dropped = set(dropped_numbers)

    def _clean_literal(match: re.Match[str]) -> str:
        raw_literal = f'"{match.group(1)}"'
        try:
            val = json.loads(raw_literal)
        except json.JSONDecodeError:
            val = match.group(1)
        if not isinstance(val, str):
            return match.group(0)
        updated = re.sub(
            r"\[(\d+)\]",
            lambda m: "" if int(m.group(1)) in dropped else m.group(0),
            val,
        )
        updated = re.sub(r"[ \t]+([.,!?;:])", r"\1", updated)
        updated = re.sub(r" {2,}", " ", updated).strip()
        return json.dumps(updated, ensure_ascii=False)

    return _STRING_LITERAL_RE.sub(_clean_literal, program)


def strip_bad_sentences_from_openui(
    program: str,
    bad_sentence_keys: set[str],
    key_fn: Any,
) -> str:
    """Remove sentences that failed chart validation from OpenUI string literals.

    Mirrors the markdown path: a sentence whose chart claim was wrong is
    removed from the user-facing text instead of being shown flagged. The
    OpenUI program structure stays valid; an emptied prose string is legal.
    """
    if not bad_sentence_keys:
        return program

    def _clean_literal(match: re.Match[str]) -> str:
        raw_literal = f'"{match.group(1)}"'
        try:
            val = json.loads(raw_literal)
        except json.JSONDecodeError:
            return match.group(0)
        if not isinstance(val, str) or not val.strip():
            return match.group(0)
        parts = re.split(r"(?<=[.!?।])\s+|\n+", val.strip())
        non_empty = [s for s in parts if s.strip()]
        kept = [s for s in non_empty if key_fn(s) not in bad_sentence_keys]
        if len(kept) == len(non_empty):
            return match.group(0)
        return json.dumps(" ".join(kept).strip(), ensure_ascii=False)

    followup_re = re.compile(r"^\s*\w+\s*=\s*FollowUpChip\s*\(")
    cleaned_lines = [
        line if followup_re.match(line) else _STRING_LITERAL_RE.sub(_clean_literal, line)
        for line in program.splitlines()
    ]
    return drop_empty_followups("\n".join(cleaned_lines))


def drop_empty_followups(program: str) -> str:
    """Remove empty FollowUpChip statements and their references in root.

    A cleaned note may become empty and is hidden by the UI; an empty
    follow-up chip would render as a blank button, so drop it completely.
    """
    empty_ids: set[str] = set()
    kept_lines: list[str] = []
    assign_re = re.compile(r"^\s*(\w+)\s*=\s*FollowUpChip\s*\(\s*(?:''|\"\")\s*\)\s*$")
    for line in program.splitlines():
        match = assign_re.match(line)
        if match:
            empty_ids.add(match.group(1))
            continue
        kept_lines.append(line)
    if not empty_ids:
        return program
    cleaned = "\n".join(kept_lines)
    for ident in empty_ids:
        cleaned = re.sub(rf"\b{re.escape(ident)}\b\s*,\s*", "", cleaned)
        cleaned = re.sub(rf",\s*\b{re.escape(ident)}\b", "", cleaned)
    return cleaned


def build_openui_fallback(
    question: str,
    results: list[SearchResult],
    birth_context: dict[str, Any] | None = None,
    language: str = "en",
    notice: str | None = None,
) -> str:
    """Deterministically build a valid OpenUI Lang program from retrieved context."""
    is_ne = (language or "en").lower().strip() in ("ne", "nepali", "nep")
    lines: list[str] = []
    section_refs: list[str] = []

    title = "शास्त्रीय ज्योतिष परामर्श" if is_ne else "Classical Jyotish Consultation"
    has_chart = bool(birth_context and isinstance(birth_context.get("planets"), list))
    if not results and not has_chart:
        summary = (
            "यस प्रश्नका लागि ग्रन्थहरूमा सान्दर्भिक सन्दर्भ फेला परेन।"
            if is_ne
            else "No relevant scriptural references were found in the indexed corpus for this query."
        )
        if notice:
            summary = f"[{notice}] {summary}"
        return f"root = VedicReading({_q(title)}, {_q(summary)}, null, [])"

    if not results:
        summary = (
            "शास्त्रीय ग्रन्थमा प्रत्यक्ष श्लोक फेला नपरे पनि तपाईंको कुण्डली गणनाको आधारमा विवरण प्रस्तुत छ।"
            if is_ne
            else "No direct corpus passage matched; showing deterministic natal chart placements."
        )
    else:
        summary = (
            f"'{question}' सम्बन्धी {len(results)} प्रामाणिक शास्त्रीय सन्दर्भ र कुण्डली विश्लेषण:"
            if is_ne
            else f"Grounded synthesis for '{question}' using {len(results)} classical scriptural references."
        )
    if notice:
        summary = f"[{notice}] {summary}"
    lineage = "निरयण लाहिरी · Swiss Ephemeris" if is_ne else "Sidereal Lahiri · Swiss Ephemeris"

    # Optional natal chart section if birth_context is available
    if birth_context and isinstance(birth_context.get("planets"), list):
        graha_refs: list[str] = []
        for idx, p in enumerate(birth_context["planets"][:4], start=1):
            if not isinstance(p, dict) or not p.get("name"):
                continue
            gid = f"g{idx}"
            graha_refs.append(gid)
            planet_name = str(p.get("name", ""))
            sign_name = str(p.get("sign", ""))
            house_num = int(p.get("house", 1) or 1)
            deg_val = p.get("degree")
            deg_str = f"{float(deg_val):.2f}°" if isinstance(deg_val, (int, float)) else None
            raw_dignity = str(p.get("dignity", "")).lower()
            dignity: str | None = (
                raw_dignity
                if raw_dignity
                in {
                    "exalted",
                    "own",
                    "moolatrikona",
                    "friend",
                    "neutral",
                    "enemy",
                    "debilitated",
                }
                else None
            )
            nak = p.get("nakshatra")
            pada = p.get("pada")
            nak_str = f"{nak} Pada {pada}" if nak and pada else (str(nak) if nak else None)
            retro = bool(p.get("retrograde", False))
            note = (
                f"भाव {house_num} ({sign_name}) मा अवस्थित।"
                if is_ne
                else f"Placed in House {house_num} ({sign_name})."
            )
            lines.append(
                f"{gid} = GrahaCard({_q(planet_name)}, {_q(sign_name)}, {house_num}, "
                f"{_q(deg_str)}, {_q(dignity)}, {_q(nak_str)}, {_q(retro)}, {_q(note)})"
            )

        if graha_refs:
            s_chart = "s_chart"
            section_refs.append(s_chart)
            heading = "कुण्डलीका प्रमुख ग्रहहरू" if is_ne else "Key Natal Placements"
            prose = (
                "तपाईंको जन्म कुण्डलीका मुख्य ग्रह स्थितिहरूको सारांश:"
                if is_ne
                else "Primary planetary placements from your calculated sidereal chart:"
            )
            lines.append(f"{s_chart} = SectionBlock({_q(heading)}, {_q(prose)}, [{', '.join(graha_refs)}])")

        dashas = birth_context.get("dashas")
        if isinstance(dashas, dict) and dashas.get("current_md"):
            d_id = "d1"
            section_refs.append(d_id)
            raw_md = dashas.get("current_md")
            raw_ad = dashas.get("current_ad")
            if isinstance(raw_md, dict):
                md = str(raw_md.get("lord") or "")
                start = str(raw_md.get("start") or "")[:10]
                end = str(raw_md.get("end") or "")[:10]
            else:
                md = str(raw_md)
                start = str(dashas.get("current_md_start") or "")[:10]
                end = str(dashas.get("current_md_end") or "")[:10]
            ad = raw_ad.get("lord") if isinstance(raw_ad, dict) else raw_ad
            interp = (
                f"वर्तमान {md} महादशा अवधि सक्रिय छ।"
                if is_ne
                else f"Currently running {md} Mahadasha period."
            )
            lines.append(
                f"{d_id} = DashaTimeline({_q(md)}, {_q(ad)}, {_q(start)}, {_q(end)}, 50, {_q(interp)})"
            )

    # Follow-up chip
    f1 = "f1"
    section_refs.append(f1)
    followup = (
        "वर्तमान दशा र गोचर अनुसार यसको व्यावहारिक उपाय के हुन सक्छ?"
        if is_ne
        else "What practical remedies and timing apply under my current Dasha?"
    )
    lines.append(f"{f1} = FollowUpChip({_q(followup)})")

    root_line = f"root = VedicReading({_q(title)}, {_q(summary)}, {_q(lineage)}, [{', '.join(section_refs)}])"
    return "\n".join([root_line, *lines])
