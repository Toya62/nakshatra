"""
Nakshatra Corpus Ingestion
Two-tier chunker for classical Vedic astrology texts.

Tier 1 (strict): verse header regex ("Chapter X, Verse Y:", "Ch. X, Shloka Y:",
"X.Y:") produces one chunk per verse with precise citation metadata.

Tier 2 (fallback): paragraph chunker with 300-600 character bounds, retaining
chapter context, for texts without machine-readable verse numbering.

License gate: every work directory under the corpus root must contain a
meta.json with work, translator, and license fields; ingestion fails without it.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from pydantic import BaseModel, Field

from nakshatra.ai.splitter import TextSplitter
from nakshatra.core import NAKSHATRAS, VEDIC_PLANETS

MIN_CHUNK_CHARS = 300
MAX_CHUNK_CHARS = 600

# Classical yoga and technical terms for topic tagging
YOGA_TERMS = [
    "Pancha Mahapurusha",
    "Ruchaka",
    "Bhadra",
    "Hamsa",
    "Malavya",
    "Sasa",
    "Gaja Kesari",
    "Kemadruma",
    "Neechabhanga",
    "Sunapha",
    "Anapha",
    "Dhurdhura",
    "Chandra Mangala",
    "Adhi Yoga",
    "Budhaditya",
    "Vesi Yoga",
    "Vasi Yoga",
    "Ubhayachari",
    "Amala Yoga",
    "Dhana Yoga",
    "Raja Yoga",
    "Viparita Raja",
    "Harsha Yoga",
    "Sarala Yoga",
    "Vimala Yoga",
    "Maraka",
    "Yogakaraka",
    "Karakamsa",
    "Atmakaraka",
    "Amatyakaraka",
    "Darakaraka",
    "Arudha Lagna",
    "Upapada Lagna",
    "Argala",
    "Chara Dasha",
    "Nabhasa",
    "Bhrigu Bindu",
    "Sade Sati",
    "Ashtama Shani",
    "Kantaka Shani",
    "Chandrashtama",
    "Chandra Lagna",
]

# Bodies for topic tagging (grahas + nodes + angles)
TOPIC_BODIES = VEDIC_PLANETS + ["Rahu", "Ketu", "Lagna", "Ascendant"]

COMMON_CORPUS_WORDS = {
    "the",
    "in",
    "of",
    "and",
    "to",
    "a",
    "is",
    "will",
    "he",
    "lord",
    "house",
    "planet",
    "planets",
    "sign",
    "signs",
    "sage",
    "maitreya",
    "parasara",
    "ascendant",
    "moon",
    "sun",
    "mars",
    "jupiter",
    "venus",
    "saturn",
    "rahu",
    "ketu",
    "from",
    "with",
    "by",
    "for",
    "as",
    "his",
    "her",
    "that",
    "this",
    "be",
    "are",
    "or",
    "an",
    "at",
    "if",
    "born",
    "native",
    "effects",
    "results",
    "chapter",
    "verse",
    "shloka",
    "bhavas",
    "bhava",
    "rasi",
    "degrees",
    "dasha",
    "ashtakavarga",
    "bindus",
    "yoga",
    "yogas",
    "good",
    "wealth",
    "gives",
    "full",
    "aspect",
    "also",
    "person",
    "said",
    "tell",
    "brahmin",
    "venerable",
    "who",
    "when",
    "one",
    "all",
    "its",
    "not",
    "have",
    "been",
}


KNOWN_LOW_VOWEL_WORDS = {
    "strength",
    "strengths",
    "through",
    "throughout",
    "twelfth",
    "length",
    "lengths",
    "rhythm",
    "rhythms",
    "bright",
    "flight",
}


def is_junk_ocr_word(w: str) -> bool:
    """Detect typical OCR scanner junk tokens (e.g. 'wtwfircl', 'wbravttk', 'qtn')."""
    w_low = w.lower()
    if w_low in KNOWN_LOW_VOWEL_WORDS or w_low in COMMON_CORPUS_WORDS:
        return False
    if any(w_low.startswith(p) for p in ("wtw", "wbr", "qtn", "vjqu", "stwn", "tjv", "xjk", "zxc", "htjn", "rsfif", "pl^")):
        return True
    vowels = len(re.findall(r"[aeiouy]", w_low))
    if len(w_low) >= 5 and vowels == 0:
        return True
    if len(w_low) >= 7 and (vowels / len(w_low)) < 0.15:
        return True
    return False


def _corrupted_glyph_reason(line_s: str) -> str | None:
    """Reason a line is OCR/glyph noise, or None if the line is kept.

    Single source of truth for :func:`is_corrupted_glyph_line` and the
    per-work OCR quality report (:func:`ocr_cleaning_report`): the
    branch order and thresholds here are the heuristics, unchanged.
    """
    if not line_s:
        return None
    # Numbers, punctuation, quotes, or isolated brackets only (page numbers, line numbers, verse separators)
    if re.match(r"^[\d\s\.\,\'\"\‘\’\(\)\-\—\–\|\/\\!;:\[\]\*\?#\<\>\~]+$", line_s):
        return "numbers_punctuation_only"
    # Book running headers
    if re.match(
        r"^(?:Brihat Parasara Hora Sastra|Hora Sastra|BPHS|Maharishi Parasara)\s*$",
        line_s,
        re.I,
    ):
        return "running_header"
    # Chapter with page number running headers, e.g. 'Chapter 6 83'
    if re.match(r"^(?:Chapter|Ch\.?)\s*\d+\s+\d+\s*$", line_s, re.I):
        return "chapter_page_header"
    # 5+ consonants in a single token (e.g. corrupted transliterations)
    if re.search(r"\b[b-df-hj-np-tv-z]{5,}\b", line_s, re.I):
        return "consonant_cluster"
    # Isolated control or unescaped characters
    if any(c in line_s for c in ("$", "\\", "~")):
        return "control_characters"
    if "^" in line_s:
        words = re.findall(r"[a-zA-Z]+", line_s.lower())
        has_english = any(w in COMMON_CORPUS_WORDS for w in words)
        if not has_english:
            return "caret_glyph_noise"
        if any(len(w) > 3 and not re.search(r"[aeiouy]", w) for w in words):
            return "caret_glyph_noise"
    # Non-letter symbol density check
    letters = len(re.findall(r"[a-zA-Z\u0900-\u097F]", line_s))
    symbols = len(re.findall(r"[^\w\s]", line_s))
    if symbols >= 3 and symbols >= letters:
        return "symbol_density"
    words = re.findall(r"[a-zA-Z]+", line_s.lower())
    if not words:
        return "no_words"
    if any(is_junk_ocr_word(w) for w in words):
        return "junk_ocr_word"
    has_english = any(w in COMMON_CORPUS_WORDS for w in words)
    if not has_english:
        if len(line_s) < 60 and any(len(w) > 3 and not re.search(r"[aeiouy]", w) for w in words):
            return "short_no_vowel_word"
        if len(words) <= 3 and not any(len(w) > 4 for w in words):
            return "short_fragment"
    return None


def is_corrupted_glyph_line(line_s: str) -> bool:
    """Detect non-Unicode / legacy font Sanskrit glyph noise and scanner running headers."""
    return _corrupted_glyph_reason(line_s) is not None


def clean_corpus_text(text: str) -> str:
    """Sanitize scanned astrological texts: strip font glyph noise, typos, and re-join hyphenated words."""
    cleaned_lines: list[str] = []
    for line in text.splitlines():
        line_s = line.strip()
        if not line_s:
            cleaned_lines.append("")
            continue
        if is_corrupted_glyph_line(line_s):
            continue
        cleaned_lines.append(line)
    text = "\n".join(cleaned_lines)

    # 1. Reconnect hyphenated words split across lines (e.g. ex- \n altation -> exaltation)
    text = re.sub(r"([a-zA-Z]{2,})-\s*\n\s*([a-zA-Z]{2,})", r"\1\2", text)
    # 2. Fix carets embedded inside words (e.g. the^situations -> the situations)
    text = re.sub(r"([a-zA-Z]+)\^([a-zA-Z]+)", r"\1 \2", text)
    text = text.replace("^", " ")
    # 3. Fix pervasive historical OCR scan errors
    text = re.sub(r"\bcorses\b", "curses", text, flags=re.I)
    text = re.sub(r"\bbt sonlessness\b", "in childlessness", text, flags=re.I)

    return text


class OCRReport(BaseModel):
    """Per-work OCR cleaning quality: how much raw text was dropped.

    Task 13 step 7: cleaning used to silently drop lines. The counts
    come from the same :func:`is_corrupted_glyph_line` / ``is_junk_ocr_word``
    heuristics as :func:`clean_corpus_text` — thresholds unchanged — so
    the report measures the cleaning instead of redefining it.
    ``total_lines`` counts non-blank lines only (blank lines are kept as
    separators, never dropped).
    """

    work: str
    total_lines: int
    kept_lines: int
    dropped_lines: int
    dropped_fraction: float
    by_reason: dict[str, int] = Field(default_factory=dict)


def ocr_cleaning_report(text: str, work: str = "") -> OCRReport:
    """Count, per reason, the non-blank lines cleaning would drop."""
    by_reason: dict[str, int] = {}
    total = 0
    dropped = 0
    for line in text.splitlines():
        line_s = line.strip()
        if not line_s:
            continue
        total += 1
        reason = _corrupted_glyph_reason(line_s)
        if reason is not None:
            dropped += 1
            by_reason[reason] = by_reason.get(reason, 0) + 1
    return OCRReport(
        work=work,
        total_lines=total,
        kept_lines=total - dropped,
        dropped_lines=dropped,
        dropped_fraction=(dropped / total) if total else 0.0,
        by_reason=by_reason,
    )


def merge_ocr_reports(reports: list[OCRReport], work: str = "") -> OCRReport:
    """Combine per-file OCR reports into one per-work report."""
    by_reason: dict[str, int] = {}
    total = 0
    dropped = 0
    for report in reports:
        total += report.total_lines
        dropped += report.dropped_lines
        for reason, count in report.by_reason.items():
            by_reason[reason] = by_reason.get(reason, 0) + count
    return OCRReport(
        work=work,
        total_lines=total,
        kept_lines=total - dropped,
        dropped_lines=dropped,
        dropped_fraction=(dropped / total) if total else 0.0,
        by_reason=by_reason,
    )


VERSE_HEADER_PATTERNS: list[re.Pattern[str]] = [
    # "Chapter 3, Verse 12:" / "Ch. 3, Shloka 12:" / "Chapter 3 - Verse 12:"
    re.compile(
        r"^\s*\[?\s*(?:chapter|ch\.?)\s*(?P<chapter>\d+)\s*[,.\-–—]?\s*"
        r"(?:verse|shloka|sloka|sutra|v\.?)\s*(?P<verse>\d+(?:[-–—]\d+)?)\s*[:.\-–—]?\s*\]?\s*(?P<text>.*)$",
        re.IGNORECASE,
    ),
    # "Verse 12:" / "Shloka 12:" (chapter from surrounding context)
    re.compile(
        r"^\s*\[?\s*(?:verse|shloka|sloka|sutra)\s*(?P<verse>\d+(?:[-–—]\d+)?)\s*[:.\-–—]?\s*\]?\s*(?P<text>.*)$",
        re.IGNORECASE,
    ),
    # "Rule 12:" / "Aphorism 12:" / "Principle 12:" (for rule-by-rule texts like Majumdar)
    re.compile(
        r"^\s*\[?\s*(?:rule|aphorism|principle)\s*(?P<verse>\d+(?:[-–—]\d+)?)\s*[:.\-–—]?\s*\]?\s*(?P<text>.*)$",
        re.IGNORECASE,
    ),
    # "3.12:" decimal chapter.verse numbering with colon (chapter 1-99, verse 1-999)
    re.compile(
        r"^\s*(?P<chapter>[1-9]\d{0,1})\.(?P<verse>[1-9]\d{0,2})"
        r"\s*[:]\s*(?P<text>\S.*)$",
    ),
    # "3-12:" hyphen chapter-verse numbering with colon (e.g. "3-12: Saturn...")
    re.compile(
        r"^\s*(?P<chapter>[1-9]\d{0,1})[-–—](?P<verse>[1-9]\d{0,2})"
        r"\s*[:]\s*(?P<text>\S.*)$",
    ),
    # Verse range in current chapter (e.g. "1-4. Maitreya said..." or "5. The Sage said..." or "-9-12. Sri Vishnu...")
    re.compile(
        r"^\s*[-–—]?\s*(?P<verse>\d+(?:[-–—]\d+)?)\.\s+(?P<text>[A-Za-z‘'\"“].*)$",
    ),
]

CHAPTER_HEADER_PATTERN = re.compile(
    r"^\s*(?:#+\s*)?(?:chapter|ch\.?)\s*(?P<chapter>\d+)\s*[:.\-–—]?\s*$",
    re.IGNORECASE,
)


class CorpusChunk(BaseModel):
    """Single retrievable chunk of corpus text with citation metadata."""

    work: str
    chapter: str = Field(default="", description="Chapter number/label")
    verse: str = Field(default="", description="Verse number/label")
    text: str
    topics: list[str] = Field(default_factory=list)
    source_file: str
    char_start: int = Field(..., ge=0, description="Approximate offset in source file")
    char_end: int = Field(..., ge=0)
    tier: str = Field(..., description="'verse' (strict) or 'paragraph' (fallback)")


class WorkMeta(BaseModel):
    """Provenance metadata for a corpus work (license gate)."""

    work: str
    translator: str = ""
    license: str = Field(..., description="License of the translation (e.g. 'Public Domain')")
    source: str = ""


class IngestReport(BaseModel):
    """Per-work ingestion statistics."""

    work: str
    files: int
    chunks: int
    verse_chunks: int
    paragraph_chunks: int
    translator: str = ""
    license: str
    # Task 13 step 7: per-work OCR cleaning quality (None for reports
    # built before this step). Thresholds unchanged; see OCRReport.
    ocr: OCRReport | None = None


class IngestResult(BaseModel):
    """Full corpus ingestion result."""

    reports: list[IngestReport] = Field(default_factory=list)
    total_chunks: int
    total_files: int
    embedding_model: str = ""


def _match_verse_header(line: str) -> re.Match[str] | None:
    """Try verse header patterns; decimal/hyphen limited to short lines."""
    for i, pattern in enumerate(VERSE_HEADER_PATTERNS):
        if i >= 3 and len(line) > 100:
            continue
        match = pattern.match(line)
        if match:
            return match
    return None


def tag_topics(text: str) -> list[str]:
    """Extract topical keywords (grahas, nakshatras, houses, yogas) from text."""
    topics: set[str] = set()
    lower = text.lower()

    for body in TOPIC_BODIES:
        if re.search(rf"\b{re.escape(body.lower())}\b", lower):
            topics.add(body)

    for nakshatra, _lord in NAKSHATRAS:
        if re.search(rf"\b{re.escape(nakshatra.lower())}\b", lower):
            topics.add(nakshatra)

    for match in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)\s+house\b", lower):
        topics.add(f"House {match.group(1)}")
    for match in re.finditer(r"\bhouse\s+(\d{1,2})\b", lower):
        topics.add(f"House {match.group(1)}")

    for term in YOGA_TERMS:
        if term.lower() in lower:
            topics.add(term)

    return sorted(topics)


def _split_into_pieces(
    body: str,
    min_chars: int = MIN_CHUNK_CHARS,
    max_chars: int = MAX_CHUNK_CHARS,
    splitter: TextSplitter | None = None,
) -> list[tuple[int, int, str]]:
    """Split verse/paragraph text into pieces bounded by min/max characters.

    Uses TextSplitter with protected pattern preservation (tables, math, code,
    formulas) and smart word boundary splitting.

    Returns (char_start, char_end, piece) triples with offsets relative
    to the stripped body, from ``TextSplitter.split_text()`` — so a
    citation can locate the passage (Task 13 step 7). Previously this
    returned bare strings and every chunk from one body got the same
    offsets.
    """
    stripped = body.strip()
    if not stripped:
        return []
    if len(stripped) <= max_chars:
        return [(0, len(stripped), stripped)]

    active_splitter = splitter or TextSplitter(
        chunk_size=max_chars,
        chunk_overlap=80,
    )
    result: list[tuple[int, int, str]] = []
    for start, end, piece in active_splitter.split_text(stripped):
        clean_piece = piece.strip()
        if not clean_piece:
            continue
        # Offsets are relative to the unstripped piece; shift past the
        # leading whitespace strip so the slice locates the clean piece.
        lead = len(piece) - len(piece.lstrip())
        adj_start = start + lead
        result.append((adj_start, adj_start + len(clean_piece), clean_piece))
    return result if result else [(0, len(stripped), stripped)]


def chunk_text(
    text: str,
    work: str,
    source_file: str,
    min_chars: int = MIN_CHUNK_CHARS,
    max_chars: int = MAX_CHUNK_CHARS,
    splitter: TextSplitter | None = None,
) -> tuple[list[CorpusChunk], dict[str, int]]:
    """Chunk a corpus text into citable pieces using the two-tier strategy.

    Returns (chunks, stats) where stats counts verse-tier vs paragraph-tier chunks.
    """
    chunks: list[CorpusChunk] = []
    stats = {"verse": 0, "paragraph": 0}

    chapter_ctx = ""
    verse_ctx = ""
    saw_verse_header = False
    buf: list[str] = []
    buf_start = 0
    offset = 0

    def flush(tier: str) -> None:
        nonlocal buf, buf_start, verse_ctx
        joined = "\n".join(buf)
        body = joined.strip()
        buf = []
        if not body:
            return
        # The body is stripped, so pieces start past any leading
        # whitespace of the joined buffer; account for it so offsets
        # stay in sanitized-text coordinates.
        body_lead = len(joined) - len(joined.lstrip())
        pieces = _split_into_pieces(body, min_chars, max_chars, splitter=splitter)
        for start, end, piece in pieces:
            clean_piece = piece.strip()
            if len(clean_piece) < 5:
                continue
            words = re.findall(r"[a-zA-Z]+", clean_piece.lower())
            if not words or (len(words) <= 2 and not any(w in COMMON_CORPUS_WORDS for w in words)):
                continue
            chunk = CorpusChunk(
                work=work,
                chapter=chapter_ctx,
                verse=verse_ctx,
                text=clean_piece,
                topics=tag_topics(clean_piece),
                source_file=source_file,
                char_start=buf_start + body_lead + start,
                char_end=buf_start + body_lead + end,
                tier=tier,
            )
            chunks.append(chunk)
            stats[tier] += 1

    sanitized = clean_corpus_text(text)
    for line in sanitized.splitlines():
        line_len = len(line) + 1  # +1 for the newline

        chapter_match = CHAPTER_HEADER_PATTERN.match(line)
        if chapter_match:
            flush("verse" if saw_verse_header else "paragraph")
            chapter_ctx = chapter_match.group("chapter")
            offset += line_len
            continue

        verse_match = _match_verse_header(line)
        if verse_match:
            flush("verse" if saw_verse_header else "paragraph")
            saw_verse_header = True
            groups = verse_match.groupdict()
            chapter_ctx = groups.get("chapter") or chapter_ctx
            verse_ctx = groups["verse"]
            trailing = verse_match.group("text").strip()
            buf = [trailing] if trailing else []
            # The body starts at the trailing text itself, not at the
            # header prefix ("Chapter 1, Verse 1: "), so offsets point
            # at the citable text (Task 13 step 7).
            buf_start = (
                offset + verse_match.start("text") if trailing else offset + line_len
            )
            offset += line_len
            continue

        if not buf:
            # First line of a new body: it starts here.
            buf_start = offset
        buf.append(line)
        offset += line_len

    flush("verse" if saw_verse_header else "paragraph")
    return chunks, stats


def _load_work_meta(work_dir: Path) -> WorkMeta:
    """Load and validate a work's meta.json (license gate)."""
    meta_path = work_dir / "meta.json"
    if not meta_path.is_file():
        raise ValueError(
            f"License gate: missing meta.json in {work_dir}. "
            "Each corpus work directory must contain meta.json with "
            "'work', 'translator', and 'license' fields."
        )
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid meta.json in {work_dir}: {e}") from e
    try:
        meta = WorkMeta(**data)
    except Exception as e:
        raise ValueError(f"Invalid meta.json fields in {work_dir}: {e}") from e
    if not meta.license.strip():
        raise ValueError(f"License gate: empty 'license' in {meta_path}")
    return meta


def ingest_corpus(corpus_dir: str | Path, out_dir: str | Path) -> IngestResult:
    """Ingest all works under corpus_dir into out_dir (JSONL + manifest).

    Directory layout:
        corpus/
          bphs/
            meta.json      # work, translator, license (license gate)
            bphs_text.txt
          phaladeepika/
            meta.json
            phaladeepika.txt

    Output:
        out_dir/corpus.jsonl   # one CorpusChunk per line
        out_dir/manifest.json  # IngestResult summary
    """
    corpus_path = Path(corpus_dir)
    if not corpus_path.is_dir():
        raise ValueError(f"Corpus directory not found: {corpus_path}")

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    reports: list[IngestReport] = []
    all_chunks: list[CorpusChunk] = []
    total_files = 0

    for work_dir in sorted(p for p in corpus_path.iterdir() if p.is_dir()):
        meta = _load_work_meta(work_dir)  # license gate

        work_chunks: list[CorpusChunk] = []
        work_files = 0
        work_ocr: list[OCRReport] = []
        text_files = sorted(list(work_dir.glob("*.txt")) + list(work_dir.glob("*.md")))
        for text_file in text_files:
            text = text_file.read_text(encoding="utf-8")
            work_ocr.append(ocr_cleaning_report(text, work=meta.work))
            chunks, _stats = chunk_text(text, work=meta.work, source_file=text_file.name)
            work_chunks.extend(chunks)
            work_files += 1

        total_files += work_files
        all_chunks.extend(work_chunks)
        reports.append(
            IngestReport(
                work=meta.work,
                files=work_files,
                chunks=len(work_chunks),
                verse_chunks=sum(1 for c in work_chunks if c.tier == "verse"),
                paragraph_chunks=sum(1 for c in work_chunks if c.tier == "paragraph"),
                translator=meta.translator,
                license=meta.license,
                ocr=merge_ocr_reports(work_ocr, work=meta.work),
            )
        )

    jsonl_path = out_path / "corpus.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as f:
        for chunk in all_chunks:
            f.write(chunk.model_dump_json() + "\n")

    from nakshatra.ai.embeddings import get_default_embedding_model

    result = IngestResult(
        reports=reports,
        total_chunks=len(all_chunks),
        total_files=total_files,
        embedding_model=get_default_embedding_model(),
    )
    (out_path / "manifest.json").write_text(
        json.dumps(result.model_dump(), indent=2), encoding="utf-8"
    )
    return result
