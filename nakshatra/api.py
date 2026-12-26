"""
Nakshatra: The Science of Light
FastAPI application exposing high-precision Swiss Ephemeris chart calculation,
120-year Vimshottari Dashas, Shodashavarga (D1-D60), Ashtakavarga (337 SAV),
Shadbala, Gochar transits, 30-day transit scanner, Classical Parashari Yogas,
Dual-System Remedies (Parashari & Lal Kitab), 36-point Ashtakoota compatibility,
Muhurtha election timings, 5-limb Panchanga, Bikram Sambat conversion,
Sanskrit Devanagari nomenclature, and RAG corpus consultation as JSON or formatted text.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import queue
import secrets
import tempfile
import threading
import time
from calendar import monthrange
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

import anyio
from dotenv import load_dotenv
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response, StreamingResponse
from pydantic import BaseModel, Field, field_validator, model_validator

from nakshatra.additional_lagnas import (
    SpecialLagnasReport,
)
from nakshatra.ai.corpus import IngestResult
from nakshatra.ai.embeddings import SearchResult
from nakshatra.ai.memory import compute_chart_hash, default_session_memory
from nakshatra.ai.service import RAGService, validate_birth_context
from nakshatra.ai.synthesize import Answer
from nakshatra.auth_store import UsageStatus, UserRecord
from nakshatra.auth_tokens import (
    create_access_token,
    decode_access_token,
    verify_google_id_token,
)
from nakshatra.calendar_bs import (
    DEVANAGARI_NAKSHATRAS,
    DEVANAGARI_PLANETS,
    DEVANAGARI_SIGNS,
    BikramSambatDate,
    GregorianDate,
    ad_to_bs,
    bs_to_ad,
)
from nakshatra.chakra import (
    ChakraReport,
)
from nakshatra.client_ip import get_client_ip
from nakshatra.compatibility import (
    CompatibilityReport,
    evaluate_chart_kuja_dosha,
)
from nakshatra.config import settings
from nakshatra.core import (
    Ayanamsa,
    BirthData,
    ChartData,
    HouseSystem,
    calculate_chart,
)
from nakshatra.dasha_systems import calculate_tribhagi_dasha, calculate_yogini_dasha
from nakshatra.doshas import analyze_all_doshas
from nakshatra.engine import default_engine
from nakshatra.geocoding import (
    PlaceResult,
    TimezoneOffsetInfo,
    resolve_timezone_offset,
    search_places,
)
from nakshatra.kalsarp import (
    KalsarpReport,
)
from nakshatra.licensing import get_licensing_statement
from nakshatra.muhurtha import (
    MuhurthaReport,
)
from nakshatra.panchanga import PanchangaData, calculate_panchanga
from nakshatra.privacy import (
    PrivacyMiddleware,
    get_privacy_statement,
    setup_privacy_logging,
)
from nakshatra.rashi_fal import (
    RashiFalReport,
    calculate_rashi_fal,
)
from nakshatra.rate_limit import RateLimitMiddleware
from nakshatra.sapana_fal import search_sapana_fal
from nakshatra.tenancy import TenantContext, default_tenant_registry
from nakshatra.transits import (
    TransitReport,
    TransitWindowReport,
    calculate_transits,
    scan_sade_sati_and_double_transit,
    scan_transit_window,
)
from nakshatra.varshaphal import (
    VarshaphalReport,
    calculate_varshaphal,
)
from nakshatra.yogas import (
    YogaResult,
    detect_yogas,
    format_yogas_markdown,
    format_yogas_table,
)

load_dotenv()

_ai_obs_logger = logging.getLogger("nakshatra.ai.observability")

SUPPORTED_FORMATS = ("json", "table", "markdown", "csv", "diagram")

# Request bounds for AI and account payloads. Generous enough for real use
# (a full chart model_dump is about 205 KB) while blocking unbounded bodies.
_MAX_AI_QUESTION_CHARS = 4000
_MAX_CHAT_HISTORY_MESSAGES = 20
_MAX_SESSION_ID_CHARS = 128
_MAX_BIRTH_CONTEXT_BYTES = 512 * 1024
_MAX_ACK_SNAPSHOT_BYTES = 4096
_DEFAULT_FREE_USER_IP_DAILY_LIMIT = 25

FORMAT_CONTENT_TYPES = {
    "json": "application/json",
    "table": "text/plain; charset=utf-8",
    "markdown": "text/markdown; charset=utf-8",
    "csv": "text/csv; charset=utf-8",
    "diagram": "text/plain; charset=utf-8",
}


class ChartRequest(BaseModel):
    """Birth chart calculation request."""

    year: int = Field(..., ge=1, le=3000, description="Birth year")
    month: int = Field(..., ge=1, le=12, description="Birth month")
    day: int = Field(..., ge=1, le=31, description="Birth day")
    hour: int = Field(..., ge=0, le=23, description="Birth hour (24-hour format)")
    minute: int = Field(..., ge=0, le=59, description="Birth minute")
    second: int = Field(0, ge=0, le=59, description="Birth second")
    latitude: float = Field(..., ge=-90, le=90, description="Birth latitude")
    longitude: float = Field(..., ge=-180, le=180, description="Birth longitude")
    timezone: str = Field(
        ..., description="IANA timezone (e.g., 'America/New_York', 'Asia/Kolkata')"
    )
    place_name: str | None = Field(None, description="Place name for reference")

    ayanamsa: Ayanamsa = Field(
        Ayanamsa.JHORA_LAHIRI, description="Ayanamsa system (default: jhora_lahiri)"
    )
    house_system: HouseSystem = Field(
        HouseSystem.WHOLE_SIGN, description="House system (default: WholeSign)"
    )

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except Exception as exc:
            raise ValueError(f"Unknown IANA timezone: {v!r}") from exc
        return v

    @model_validator(mode="after")
    def validate_calendar_date(self) -> ChartRequest:
        try:
            datetime(self.year, self.month, self.day)
        except ValueError as exc:
            raise ValueError(f"Invalid birth date: {exc}") from exc
        return self


class ChartResponse(BaseModel):
    """Birth chart calculation response."""

    success: bool = True
    data: ChartData
    meta: dict = Field(default_factory=dict)


class TransitRequest(BaseModel):
    """Transit (Gochar) calculation request: natal birth data + optional transit time/place."""

    year: int = Field(..., ge=1, le=3000, description="Natal birth year")
    month: int = Field(..., ge=1, le=12, description="Natal birth month")
    day: int = Field(..., ge=1, le=31, description="Natal birth day")
    hour: int = Field(..., ge=0, le=23, description="Natal birth hour (24-hour format)")
    minute: int = Field(..., ge=0, le=59, description="Natal birth minute")
    second: int = Field(0, ge=0, le=59, description="Natal birth second")
    latitude: float = Field(..., ge=-90, le=90, description="Natal birth latitude")
    longitude: float = Field(..., ge=-180, le=180, description="Natal birth longitude")
    timezone: str = Field(
        ..., description="IANA timezone (e.g., 'America/New_York', 'Asia/Kolkata')"
    )
    place_name: str | None = Field(None, description="Place name for reference")

    ayanamsa: Ayanamsa = Field(
        Ayanamsa.JHORA_LAHIRI, description="Ayanamsa system (default: jhora_lahiri)"
    )
    house_system: HouseSystem = Field(
        HouseSystem.WHOLE_SIGN, description="House system (default: WholeSign)"
    )

    transit_date: datetime | None = Field(
        None, description="Transit datetime (ISO 8601); defaults to now"
    )
    transit_latitude: float | None = Field(
        None, ge=-90, le=90, description="Transit latitude (default: natal)"
    )
    transit_longitude: float | None = Field(
        None, ge=-180, le=180, description="Transit longitude (default: natal)"
    )


class TransitResponse(BaseModel):
    """Transit (Gochar) calculation response."""

    success: bool = True
    data: TransitReport
    meta: dict = Field(default_factory=dict)


class TransitWindowRequest(BaseModel):
    """Monthly transit window scan request."""

    year: int = Field(..., ge=1, le=3000, description="Natal birth year")
    month: int = Field(..., ge=1, le=12, description="Natal birth month")
    day: int = Field(..., ge=1, le=31, description="Natal birth day")
    hour: int = Field(..., ge=0, le=23, description="Natal birth hour (24-hour format)")
    minute: int = Field(..., ge=0, le=59, description="Natal birth minute")
    second: int = Field(0, ge=0, le=59, description="Natal birth second")
    latitude: float = Field(..., ge=-90, le=90, description="Natal birth latitude")
    longitude: float = Field(..., ge=-180, le=180, description="Natal birth longitude")
    timezone: str = Field(..., description="IANA timezone")
    place_name: str | None = Field(None, description="Place name")
    ayanamsa: Ayanamsa = Field(Ayanamsa.JHORA_LAHIRI)
    house_system: HouseSystem = Field(HouseSystem.WHOLE_SIGN)
    start_date: datetime | None = Field(
        None, description="Start datetime of window (defaults to now)"
    )
    days: int = Field(30, ge=1, le=180, description="Number of days to scan (default: 30)")


class TransitWindowResponse(BaseModel):
    """Monthly transit window scan response."""

    success: bool = True
    data: TransitWindowReport
    meta: dict = Field(default_factory=dict)


class SadeSatiScanRequest(BaseModel):
    """Dated Sade Sati / double-transit scan request."""

    year: int = Field(..., ge=1, le=3000, description="Natal birth year")
    month: int = Field(..., ge=1, le=12, description="Natal birth month")
    day: int = Field(..., ge=1, le=31, description="Natal birth day")
    hour: int = Field(..., ge=0, le=23, description="Natal birth hour (24-hour format)")
    minute: int = Field(..., ge=0, le=59, description="Natal birth minute")
    second: int = Field(0, ge=0, le=59, description="Natal birth second")
    latitude: float = Field(..., ge=-90, le=90, description="Natal birth latitude")
    longitude: float = Field(..., ge=-180, le=180, description="Natal birth longitude")
    timezone: str = Field(..., description="IANA timezone")
    place_name: str | None = Field(None, description="Place name")
    ayanamsa: Ayanamsa = Field(Ayanamsa.JHORA_LAHIRI)
    house_system: HouseSystem = Field(HouseSystem.WHOLE_SIGN)
    years_back: int = Field(10, ge=1, le=30, description="Years to scan before now")
    years_forward: int = Field(10, ge=1, le=30, description="Years to scan after now")


class SadeSatiPeriod(BaseModel):
    """One dated Sade Sati phase."""

    phase: str
    start: str
    end: str
    saturn_sign: str


class DoubleTransitWindow(BaseModel):
    """One dated window where Saturn and Jupiter double-transit houses."""

    houses: list[int]
    start: str
    end: str


class SadeSatiScanData(BaseModel):
    """Dated Sade Sati periods and double-transit windows."""

    sade_sati_periods: list[SadeSatiPeriod] = Field(default_factory=list)
    double_transit_windows: list[DoubleTransitWindow] = Field(default_factory=list)


class SadeSatiScanResponse(BaseModel):
    """Dated Sade Sati / double-transit scan response."""

    success: bool = True
    data: SadeSatiScanData
    meta: dict = Field(default_factory=dict)


class PanchangaResponse(BaseModel):
    """Vedic Panchanga calculation response."""

    success: bool = True
    data: PanchangaData
    meta: dict = Field(default_factory=dict)


class YogaResponse(BaseModel):
    """Vedic Yoga detection response."""

    success: bool = True
    total: int
    data: list[YogaResult]
    meta: dict = Field(default_factory=dict)


class CompatibilityRequest(BaseModel):
    """Relationship compatibility request."""

    bride: ChartRequest
    groom: ChartRequest
    bride_name: str | None = Field(None, description="Bride name for report")
    groom_name: str | None = Field(None, description="Groom name for report")


class CompatibilityResponse(BaseModel):
    """Relationship compatibility response."""

    success: bool = True
    data: CompatibilityReport
    meta: dict = Field(default_factory=dict)


class MuhurthaRequest(BaseModel):
    """Vedic Muhurtha election request."""

    year: int = Field(..., ge=1, le=3000, description="Year")
    month: int = Field(..., ge=1, le=12, description="Month")
    day: int = Field(..., ge=1, le=31, description="Day")
    hour: int = Field(..., ge=0, le=23, description="Hour (0-23)")
    minute: int = Field(..., ge=0, le=59, description="Minute")
    second: int = Field(0, ge=0, le=59, description="Second")
    latitude: float = Field(..., ge=-90, le=90, description="Latitude")
    longitude: float = Field(..., ge=-180, le=180, description="Longitude")
    timezone: str = Field(..., description="IANA timezone (e.g. 'Asia/Kolkata')")
    ayanamsa: Ayanamsa = Field(Ayanamsa.JHORA_LAHIRI, description="Ayanamsa system")


class MuhurthaResponse(BaseModel):
    """Vedic Muhurtha election response."""

    success: bool = True
    data: MuhurthaReport
    meta: dict = Field(default_factory=dict)


class PredictRequest(ChartRequest):
    """Hierarchical Vedic prediction request."""

    domain: str | None = Field(
        None,
        description="Domain filter: career, relationship, wealth, spiritual_dharma, health, education, children, foreign_travel. If omitted, returns all domains.",
    )
    include_transits: bool = Field(
        True,
        description="Whether to overlay astronomical Gochar transits onto prediction.",
    )


class PredictResponse(BaseModel):
    """Hierarchical Vedic prediction response."""

    success: bool = True
    data: dict[str, Any]
    meta: dict = Field(default_factory=dict)


class RemediesRequest(ChartRequest):
    """Dual-system remedies request."""

    include_transits: bool = Field(
        True,
        description="Whether to overlay Gochar transits onto remedy assessment.",
    )


class RemediesResponse(BaseModel):
    """Dual-system remedies calculation response."""

    success: bool = True
    data: dict[str, Any]
    meta: dict = Field(default_factory=dict)


class VarshaphalRequest(ChartRequest):
    """Tajik Varshaphal (annual / Barsha Fal) request."""

    target_year: int | None = Field(
        None,
        ge=1,
        le=3000,
        description="Calendar year for the annual forecast. Defaults to current year.",
    )


class VarshaphalResponse(BaseModel):
    """Tajik Varshaphal calculation response."""

    success: bool = True
    data: VarshaphalReport
    meta: dict = Field(default_factory=dict)


class KalsarpRequest(ChartRequest):
    """Kalsarp Dosha analysis request."""


class SpecialLagnasRequest(ChartRequest):
    """Special (vishesha) lagnas calculation request."""


class ChakraRequest(ChartRequest):
    """Vedic chakra systems calculation request."""


class KalsarpResponse(BaseModel):
    """Kalsarp Dosha calculation response."""

    success: bool = True
    data: KalsarpReport
    meta: dict = Field(default_factory=dict)


class SpecialLagnasResponse(BaseModel):
    """Special lagnas calculation response."""

    success: bool = True
    data: SpecialLagnasReport
    meta: dict = Field(default_factory=dict)


class ChakraResponse(BaseModel):
    """Vedic chakra systems calculation response."""

    success: bool = True
    data: ChakraReport
    meta: dict = Field(default_factory=dict)


class RashiFalRequest(ChartRequest):
    """Rashi Fal (Moon-sign horoscope) request."""

    period: str = Field(
        "daily",
        description="Forecast period: daily, monthly, or yearly.",
    )
    reference_date: str | None = Field(
        None,
        description="Reference date YYYY-MM-DD for the forecast. Defaults to today.",
    )


class RashiFalResponse(BaseModel):
    """Rashi Fal calculation response."""

    success: bool = True
    data: RashiFalReport
    meta: dict = Field(default_factory=dict)


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "healthy"
    version: str = "0.1.0"
    ephemeris: str = "Swiss Ephemeris (pyswisseph) via mayaastrolib"
    default_ayanamsa: str = "jhora_lahiri (Traditional Lahiri, Jagannatha Hora calibrated)"


class RAGIngestRequest(BaseModel):
    """Corpus ingestion request."""

    corpus_dir: str = Field("corpus", description="Corpus directory to ingest")
    index_dir: str = Field("index", description="Index output directory")


class RAGIngestResponse(BaseModel):
    """Corpus ingestion response."""

    success: bool = True
    data: IngestResult
    meta: dict = Field(default_factory=dict)


class ChatMessage(BaseModel):
    """A single message in the conversation history."""

    role: Literal["user", "assistant"] = Field(..., description="Message role")
    content: str = Field(
        ..., min_length=1, max_length=_MAX_AI_QUESTION_CHARS, description="Message content"
    )


class RAGAskRequest(BaseModel):
    """Consultation question request."""

    question: str = Field(
        ..., min_length=1, max_length=_MAX_AI_QUESTION_CHARS, description="Consultation question"
    )
    index_dir: str = Field("index", description="Index directory to query")
    top_k: int = Field(5, ge=1, le=20, description="References to retrieve")
    birth: ChartRequest | None = Field(None, description="Optional natal chart context")
    birth_context: dict[str, Any] | None = Field(
        None, description="Optional precalculated chart dictionary"
    )
    # Multi-turn conversation history (last 10 exchanges max, oldest first).
    # Each message has role ("user" | "assistant") and content.
    chat_history: list[ChatMessage] = Field(
        default_factory=list,
        max_length=_MAX_CHAT_HISTORY_MESSAGES,
        description="Previous conversation messages",
    )
    session_id: str | None = Field(
        None,
        max_length=_MAX_SESSION_ID_CHARS,
        description="Optional client session ID for server-side conversation memory",
    )
    # Task 13 step 8: only "en"/"ne" are accepted. Anything else is a
    # validation error, surfaced as 400 by the handler below instead of
    # silently falling back to English.
    language: Literal["en", "ne"] = Field(
        "en", description="Consultation response language ('en' or 'ne')"
    )
    ui_mode: Literal["markdown", "openui"] = Field(
        "markdown", description="Response format: 'markdown' or 'openui'"
    )

    @field_validator("birth_context")
    @classmethod
    def validate_birth_context_size(
        cls, value: dict[str, Any] | None
    ) -> dict[str, Any] | None:
        if value is None:
            return value
        try:
            size = len(json.dumps(value, default=str).encode("utf-8"))
        except (TypeError, ValueError) as exc:
            raise ValueError("birth_context must be JSON serializable") from exc
        if size > _MAX_BIRTH_CONTEXT_BYTES:
            raise ValueError("birth_context is too large")
        return value


class RAGAskResponse(BaseModel):
    """Consultation answer with retrieved references."""

    success: bool = True
    data: Answer
    references: list[SearchResult]
    meta: dict = Field(default_factory=dict)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan handler."""
    # Startup: configure GDPR privacy logging and pre-load ephemeris data
    setup_privacy_logging()
    yield
    # Shutdown: cleanup if needed


app = FastAPI(
    title="Mero Nakshatra: The Science of Light",
    description=(
        "JSON API for Vedic birth charts with Vimshottari Dashas, Vargas, "
        "Ashtakavarga, Shadbala, and Gochar Transits. Compliant with AGPL-3.0 and a data-minimizing privacy policy."
    ),
    version="0.1.0",
    license_info={
        "name": "GNU Affero General Public License v3.0 (AGPL-3.0)",
        "url": "https://www.gnu.org/licenses/agpl-3.0.en.html",
    },
    terms_of_service="https://toya62-nakshatra.hf.space/privacy",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def _validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Map request validation errors to HTTP statuses.

    Task 13 step 8: an invalid ``language`` is a client error about a
    rejected value, so it is a 400 (not FastAPI's default 422): the
    value is refused instead of silently falling back to English. Every
    other validation error keeps the default 422 with FastAPI's detail
    shape, so existing behaviour (e.g. empty question -> 422) is unchanged.
    """
    errors = exc.errors()
    if any(err.get("loc") and err["loc"][-1] == "language" for err in errors):
        return JSONResponse(
            status_code=400,
            content={"detail": "Invalid language: must be 'en' or 'ne'"},
        )
    # Custom validators put the raised exception object in ctx.error; it is
    # not JSON serializable, so stringify ctx (otherwise a bad input -> 500).
    safe_errors: list[dict[str, Any]] = []
    for err in errors:
        safe: dict[str, Any] = {
            "type": err.get("type"),
            "loc": list(err.get("loc", ())),
            "msg": err.get("msg"),
        }
        if "ctx" in err and isinstance(err["ctx"], dict):
            safe["ctx"] = {k: str(v) for k, v in err["ctx"].items()}
        safe_errors.append(safe)
    return JSONResponse(status_code=422, content={"detail": safe_errors})


cors_origins_env = os.environ.get("CORS_ORIGINS", "")
if cors_origins_env.strip() == "*":
    cors_origins = ["*"]
    cors_allow_credentials = False
elif cors_origins_env.strip():
    cors_origins = [orig.strip() for orig in cors_origins_env.split(",") if orig.strip()]
    cors_allow_credentials = True
else:
    cors_origins = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://meronakshatra.tech",
        "https://www.meronakshatra.tech",
        "https://nakshatra-light.duckdns.org",
        "https://toya62-nakshatra.hf.space",
    ]
    cors_allow_credentials = True

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
    if cors_allow_credentials
    else None,
    allow_credentials=cors_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(PrivacyMiddleware)
setup_privacy_logging()

_rag_service = RAGService()


@app.get("/privacy", tags=["System"])
async def privacy_policy() -> dict[str, Any]:
    """Return the data handling and privacy statement."""
    return get_privacy_statement()


@app.get("/legal/licensing", tags=["System"])
async def licensing_policy() -> dict[str, Any]:
    """Return Swiss Ephemeris and classical corpus licensing disclosures."""
    return get_licensing_statement()


def _format_chart(chart: ChartData, fmt: str) -> Response:
    """Render a ChartData in the requested output format as a Response."""
    if fmt == "table":
        content = chart.to_table()
    elif fmt == "markdown":
        content = chart.to_markdown()
    elif fmt == "csv":
        content = chart.to_csv()
    elif fmt == "diagram":
        content = chart.to_diagram()
    else:
        content = chart.model_dump_json()
    media_type = FORMAT_CONTENT_TYPES.get(fmt, "text/plain; charset=utf-8")
    return Response(content=content, media_type=media_type)


def _attach_chart_derived_context(chart: ChartData, birth_context: dict) -> list[str]:
    """Attach transits, predictions, remedies, and Kuja Dosha to a chart dict.

    Preserves the 30-day transit window already present in
    ``chart.model_dump()``: a fresh ``calculate_transits()`` report has no
    ``window`` key, so the fresh report is merged over the existing one
    instead of overwriting it: otherwise the transit-window events the
    prompt summary tries to read are silently dropped.

    Task 13 step 8: failures are no longer swallowed silently. Each part
    that fails is recorded in ``birth_context["partial_context"]`` and
    returned, so ``build_prompt()`` can tell the model the context is
    partial (naming the missing part) instead of presenting the chart as
    complete ground truth.
    """
    missing: list[str] = []
    transits = None
    try:
        from nakshatra.transits import calculate_transits, scan_transit_window

        transits = calculate_transits(chart)
        t_dict = transits.model_dump()
        existing = birth_context.get("transits")
        if isinstance(existing, dict):
            window = existing.get("window")
            if isinstance(window, dict) and "window" not in t_dict:
                t_dict["window"] = window
        birth_context["transits"] = t_dict
        # Long-range timing: Jupiter/Saturn ingresses and stations over the
        # next 12 months activate (or delay) dasha promises. The default
        # 30-day window only carries day-to-day triggers.
        try:
            long_window = scan_transit_window(chart, days=365)
            t_dict["long_window"] = long_window.model_dump()
        except Exception:
            missing.append("long_transit_window")
    except Exception:
        missing.append("transits")
    try:
        preds = chart.get_predictions(transits=transits)
        birth_context["predictions"] = {k: v.model_dump() for k, v in preds.items()}
    except Exception:
        missing.append("predictions")
    try:
        rem = chart.get_remedies(transits=transits)
        birth_context["remedies"] = rem.model_dump()
    except Exception:
        missing.append("remedies")
    try:
        birth_context["kuja_dosha"] = evaluate_chart_kuja_dosha(chart).model_dump()
    except Exception:
        missing.append("kuja_dosha")
    if missing:
        birth_context["partial_context"] = missing
    else:
        birth_context.pop("partial_context", None)
    return missing


def _build_chart(
    request: ChartRequest | TransitRequest | TransitWindowRequest | SadeSatiScanRequest,
) -> ChartData:
    """Calculate a natal chart from a ChartRequest or TransitRequest."""
    birth = BirthData(
        year=request.year,
        month=request.month,
        day=request.day,
        hour=request.hour,
        minute=request.minute,
        second=request.second,
        latitude=request.latitude,
        longitude=request.longitude,
        timezone=request.timezone,
        place_name=request.place_name,
    )
    return default_engine.natal_chart(
        birth=birth,
        ayanamsa=request.ayanamsa,
        house_system=request.house_system,
    )


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check() -> HealthResponse:
    """Health check endpoint."""
    return HealthResponse()


@app.get("/config/defaults", tags=["System"])
async def get_config_defaults() -> dict[str, Any]:
    """Return default configuration parameters."""
    return {
        "default_lat": settings.default_lat,
        "default_lon": settings.default_lon,
        "default_timezone": settings.default_timezone,
        "default_place_name": settings.default_place_name,
        "default_ayanamsa": settings.default_ayanamsa,
        "default_house_system": settings.default_house_system,
    }


@app.get("/geocode/search", response_model=list[PlaceResult], tags=["Geocoding"])
def geocode_search(
    q: str = Query(..., min_length=1, description="Place or city name to search"),
    limit: int = Query(8, ge=1, le=50, description="Max results"),
) -> list[PlaceResult]:
    """Search places and resolve coordinates + IANA timezone."""
    return search_places(q, limit=limit)


@app.get("/geocode/timezone", response_model=TimezoneOffsetInfo, tags=["Geocoding"])
async def geocode_timezone(
    tz: str = Query(..., description="IANA timezone identifier, e.g. 'Asia/Kathmandu'"),
    year: int = Query(..., ge=1, le=3000),
    month: int = Query(..., ge=1, le=12),
    day: int = Query(..., ge=1, le=31),
    hour: int = Query(12, ge=0, le=23),
    minute: int = Query(0, ge=0, le=59),
) -> TimezoneOffsetInfo:
    """Resolve historical UTC offset and Daylight Saving Time (DST) status for an epoch."""
    try:
        return resolve_timezone_offset(tz, year, month, day, hour, minute)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid timezone or date: {str(e)}")


@app.get("/calendar/bs", response_model=BikramSambatDate, tags=["Calendar"])
async def convert_ad_to_bs(
    year: int = Query(..., ge=1, le=3000),
    month: int = Query(..., ge=1, le=12),
    day: int = Query(..., ge=1, le=31),
) -> BikramSambatDate:
    """Convert Gregorian (AD) calendar date to Nepali Bikram Sambat (BS)."""
    try:
        return ad_to_bs(year, month, day)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/calendar/bs/month", response_model=list[BikramSambatDate], tags=["Calendar"])
async def convert_ad_month_to_bs(
    year: int = Query(..., ge=1, le=3000),
    month: int = Query(..., ge=1, le=12),
) -> list[BikramSambatDate]:
    """Convert every day of a Gregorian month to Bikram Sambat, in order.

    One call for the Calendar month grid, instead of one request per day.
    Each entry is the BS date of the corresponding AD day (index + 1).
    """
    _, days_in_month = monthrange(year, month)
    return [ad_to_bs(year, month, day) for day in range(1, days_in_month + 1)]


@app.get("/calendar/ad", response_model=GregorianDate, tags=["Calendar"])
async def convert_bs_to_ad(
    year: int = Query(..., ge=1900, le=2200),
    month: int = Query(..., ge=1, le=12),
    day: int = Query(..., ge=1, le=32),
) -> GregorianDate:
    """Convert Nepali Bikram Sambat (BS) date to Gregorian (AD) calendar date."""
    try:
        return bs_to_ad(year, month, day)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/calendar/nomenclature", tags=["Calendar"])
async def calendar_nomenclature() -> dict[str, Any]:
    """Return canonical Sanskrit Devanagari nomenclature for Grahas, Rasis, and Nakshatras."""
    return {
        "planets": DEVANAGARI_PLANETS,
        "signs": DEVANAGARI_SIGNS,
        "nakshatras": DEVANAGARI_NAKSHATRAS,
    }


@app.post("/chart", response_model=ChartResponse, tags=["Chart"])
async def create_chart(
    request: ChartRequest, format: str = Query("json")
) -> ChartResponse | Response:
    """
    Calculate Vedic birth chart from birth data.

    Returns complete chart with:
    - Planetary positions (7 grahas + Ascendant + Midheaven + Rahu/Ketu nodes)
    - Sign, degree, nakshatra, pada, house, dignity, retrograde status
    - House cusps (12 houses)
    - Major aspects (conjunction, sextile, square, trine, opposition)
    - Vimshottari Dashas, Shodashavarga, Ashtakavarga, Shadbala, Upagrahas
    - Calculation metadata

    Default ayanamsa: jhora_lahiri (Traditional Lahiri, Jagannatha Hora calibrated)
    Default house system: Whole Sign (traditional Vedic)

    Add `?format=table|markdown|csv|diagram` for human-readable text output
    (default `json` returns the structured ChartResponse).
    """
    if format not in SUPPORTED_FORMATS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported format '{format}'. Use one of: {', '.join(SUPPORTED_FORMATS)}",
        )
    try:
        chart = _build_chart(request)
        if format == "json":
            return ChartResponse(
                data=chart,
                meta={
                    "ayanamsa_used": request.ayanamsa.value,
                    "house_system_used": request.house_system.value,
                    "zodiac": "sidereal",
                },
            )
        return _format_chart(chart, format)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Calculation error: {str(e)}")


@app.get("/chart", response_model=ChartResponse, tags=["Chart"])
async def create_chart_get(
    year: int = Query(..., ge=1, le=3000),
    month: int = Query(..., ge=1, le=12),
    day: int = Query(..., ge=1, le=31),
    hour: int = Query(..., ge=0, le=23),
    minute: int = Query(..., ge=0, le=59),
    second: int = Query(0, ge=0, le=59),
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    timezone: str = Query(...),
    place_name: str | None = Query(None),
    ayanamsa: Ayanamsa = Query(Ayanamsa.JHORA_LAHIRI),
    house_system: HouseSystem = Query(HouseSystem.WHOLE_SIGN),
    format: str = Query("json"),
) -> ChartResponse | Response:
    """GET endpoint for chart calculation (convenience for testing). Supports `format` param."""
    if format not in SUPPORTED_FORMATS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported format '{format}'. Use one of: {', '.join(SUPPORTED_FORMATS)}",
        )
    try:
        request = ChartRequest(
            year=year,
            month=month,
            day=day,
            hour=hour,
            minute=minute,
            second=second,
            latitude=latitude,
            longitude=longitude,
            timezone=timezone,
            place_name=place_name,
            ayanamsa=ayanamsa,
            house_system=house_system,
        )
    except ValueError as exc:
        # Validation errors (for example Feb 31 or an unknown timezone) are
        # client errors. Return 422 instead of letting them become a 500.
        details = getattr(exc, "errors", None)
        if callable(details):
            raise RequestValidationError(details()) from exc
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await create_chart(request, format=format)


@app.get("/chart/diagram", tags=["Chart"])
async def chart_diagram(
    year: int = Query(..., ge=1, le=3000),
    month: int = Query(..., ge=1, le=12),
    day: int = Query(..., ge=1, le=31),
    hour: int = Query(..., ge=0, le=23),
    minute: int = Query(..., ge=0, le=59),
    second: int = Query(0, ge=0, le=59),
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    timezone: str = Query(...),
    place_name: str | None = Query(None),
    ayanamsa: Ayanamsa = Query(Ayanamsa.JHORA_LAHIRI),
    house_system: HouseSystem = Query(HouseSystem.WHOLE_SIGN),
    varga: str = Query("D1", description="Divisional chart to render (D1, D9, D10, ...)"),
) -> PlainTextResponse:
    """Render a South Indian ASCII chart diagram for the given varga (e.g., D1, D9, D10)."""
    try:
        request = ChartRequest(
            year=year,
            month=month,
            day=day,
            hour=hour,
            minute=minute,
            second=second,
            latitude=latitude,
            longitude=longitude,
            timezone=timezone,
            place_name=place_name,
            ayanamsa=ayanamsa,
            house_system=house_system,
        )
        chart = _build_chart(request)
        return PlainTextResponse(chart.to_diagram(varga=varga))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Calculation error: {str(e)}")


@app.post("/transits", response_model=TransitResponse, tags=["Transits"])
async def create_transits(request: TransitRequest) -> TransitResponse:
    """
    Calculate Vedic transits (Gochar) for a natal chart.

    Provide the natal birth data plus an optional transit datetime and
    transit location (defaults: now, natal location). Returns a TransitReport with:
    - Transiting graha positions with houses from natal Lagna and natal Moon
    - Sade Sati phase (rising/peak/setting), Ashtama Shani, Kantaka Shani
    - Jupiter Gochar with Phaladeepika favorable-house evaluation
    - Double Transit houses (aspected by both Jupiter and Saturn)
    - SAV/BAV bindus for each transit sign

    The transit chart uses the same ayanamsa as the natal chart.
    """
    try:
        natal_chart = _build_chart(request)
        report = calculate_transits(
            natal_chart,
            transit_date=request.transit_date,
            transit_latitude=request.transit_latitude,
            transit_longitude=request.transit_longitude,
        )
        return TransitResponse(
            data=report,
            meta={
                "ayanamsa_used": request.ayanamsa.value,
                "house_system_used": request.house_system.value,
                "zodiac": "sidereal",
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Calculation error: {str(e)}")


@app.post("/transits/window", response_model=TransitWindowResponse, tags=["Transits"])
async def scan_transit_window_endpoint(request: TransitWindowRequest) -> TransitWindowResponse:
    """
    Scan upcoming monthly transit window (default 30 days) for a natal chart:
    - Planetary Ingresses (sign changes, e.g. Sun into Libra)
    - Planetary Stations (planets turning Retrograde or Direct)
    - Chandrashtama periods (Moon transiting 8th from natal Moon)
    """
    try:
        natal_chart = _build_chart(request)
        report = scan_transit_window(
            natal_chart=natal_chart,
            start_date=request.start_date,
            days=request.days,
        )
        return TransitWindowResponse(
            data=report,
            meta={
                "ayanamsa_used": request.ayanamsa.value,
                "days_scanned": request.days,
                "zodiac": "sidereal",
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Scan error: {str(e)}")


@app.post("/transits/sade-sati-scan", response_model=SadeSatiScanResponse, tags=["Transits"])
async def sade_sati_scan_endpoint(request: SadeSatiScanRequest) -> SadeSatiScanResponse:
    """
    Scan dated Sade Sati periods and double-transit windows for a natal chart.

    Ingress-based scan from years_back before now to years_forward after
    now (defaults 10 each way). Returns each Sade Sati phase with start
    and end dates, plus every window where Saturn and Jupiter together
    aspect/occupy the same houses from Lagna.
    """
    try:
        natal_chart = _build_chart(request)
        result = scan_sade_sati_and_double_transit(
            natal_chart,
            years_back=request.years_back,
            years_forward=request.years_forward,
        )
        return SadeSatiScanResponse(
            data=SadeSatiScanData(**result),
            meta={
                "ayanamsa_used": request.ayanamsa.value,
                "years_back": request.years_back,
                "years_forward": request.years_forward,
                "zodiac": "sidereal",
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Scan error: {str(e)}")


@app.get("/panchanga", response_model=PanchangaResponse, tags=["Panchanga"])
async def get_panchanga_endpoint(
    year: int = Query(..., ge=1, le=3000, description="Year"),
    month: int = Query(..., ge=1, le=12, description="Month"),
    day: int = Query(..., ge=1, le=31, description="Day"),
    hour: int = Query(..., ge=0, le=23, description="Hour (24-hour)"),
    minute: int = Query(..., ge=0, le=59, description="Minute"),
    second: int = Query(0, ge=0, le=59, description="Second"),
    latitude: float = Query(..., ge=-90, le=90, description="Latitude"),
    longitude: float = Query(..., ge=-180, le=180, description="Longitude"),
    timezone: str = Query(..., description="IANA timezone (e.g. 'Asia/Kathmandu')"),
    ayanamsa: Ayanamsa = Query(Ayanamsa.JHORA_LAHIRI, description="Ayanamsa system"),
    format: str = Query("json", description="Output format: json, table"),
) -> PanchangaResponse | Response:
    """Calculate 5-limb Vedic Panchanga (Tithi, Vara, Nakshatra, Yoga, Karana)."""
    try:
        dt = datetime(year, month, day, hour, minute, second)
        p = calculate_panchanga(dt, latitude, longitude, timezone, ayanamsa=ayanamsa)
        if format == "table":
            return Response(content=p.to_table(), media_type="text/plain; charset=utf-8")
        return PanchangaResponse(
            data=p,
            meta={
                "ayanamsa": ayanamsa.value,
                "timezone": timezone,
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Calculation error: {str(e)}")


@app.post("/panchanga", response_model=PanchangaResponse, tags=["Panchanga"])
async def create_panchanga_endpoint(
    request: ChartRequest,
    format: str = Query("json", description="Output format: json, table"),
) -> PanchangaResponse | Response:
    """Calculate 5-limb Vedic Panchanga from birth request data."""
    try:
        dt = datetime(
            request.year, request.month, request.day, request.hour, request.minute, request.second
        )
        p = calculate_panchanga(
            dt, request.latitude, request.longitude, request.timezone, ayanamsa=request.ayanamsa
        )
        if format == "table":
            return Response(content=p.to_table(), media_type="text/plain; charset=utf-8")
        return PanchangaResponse(
            data=p,
            meta={
                "ayanamsa": request.ayanamsa.value,
                "timezone": request.timezone,
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Calculation error: {str(e)}")


@app.get("/yogas", response_model=YogaResponse, tags=["Yogas"])
async def get_yogas_endpoint(
    year: int = Query(..., ge=1, le=3000),
    month: int = Query(..., ge=1, le=12),
    day: int = Query(..., ge=1, le=31),
    hour: int = Query(..., ge=0, le=23),
    minute: int = Query(..., ge=0, le=59),
    second: int = Query(0, ge=0, le=59),
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    timezone: str = Query(...),
    ayanamsa: Ayanamsa = Query(Ayanamsa.JHORA_LAHIRI),
    house_system: HouseSystem = Query(HouseSystem.WHOLE_SIGN),
    format: str = Query("json", description="Output format: json, table, markdown"),
) -> YogaResponse | Response:
    """Detect classical Vedic Yogas in a birth chart."""
    try:
        birth = BirthData(
            year=year,
            month=month,
            day=day,
            hour=hour,
            minute=minute,
            second=second,
            latitude=latitude,
            longitude=longitude,
            timezone=timezone,
        )
        chart = calculate_chart(birth=birth, ayanamsa=ayanamsa, house_system=house_system)
        yogas_list = detect_yogas(chart)
        if format == "table":
            return Response(
                content=format_yogas_table(yogas_list), media_type="text/plain; charset=utf-8"
            )
        if format == "markdown":
            return Response(
                content=format_yogas_markdown(yogas_list), media_type="text/markdown; charset=utf-8"
            )
        return YogaResponse(
            total=len(yogas_list),
            data=yogas_list,
            meta={
                "ayanamsa": ayanamsa.value,
                "house_system": house_system.value,
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Calculation error: {str(e)}")


@app.post("/yogas", response_model=YogaResponse, tags=["Yogas"])
async def create_yogas_endpoint(
    request: ChartRequest,
    format: str = Query("json", description="Output format: json, table, markdown"),
) -> YogaResponse | Response:
    """Detect classical Vedic Yogas from ChartRequest JSON."""
    try:
        chart = _build_chart(request)
        yogas_list = detect_yogas(chart)
        if format == "table":
            return Response(
                content=format_yogas_table(yogas_list), media_type="text/plain; charset=utf-8"
            )
        if format == "markdown":
            return Response(
                content=format_yogas_markdown(yogas_list), media_type="text/markdown; charset=utf-8"
            )
        return YogaResponse(
            total=len(yogas_list),
            data=yogas_list,
            meta={
                "ayanamsa": request.ayanamsa.value,
                "house_system": request.house_system.value,
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Calculation error: {str(e)}")


@app.post("/predict", response_model=PredictResponse, tags=["Prediction"])
async def predict_endpoint(request: PredictRequest) -> PredictResponse:
    """
    Deterministic 5-step classical Vedic predictive synthesis across core life domains.
    Evaluates Natal Promise (D1), Varga Confirmations (D9/D10), Vimshottari Dasha triggers,
    astronomical Gochar transits (Double Transits, Sade Sati), and active Yogas.
    """
    try:
        chart = _build_chart(request)
        transits = None
        if request.include_transits:
            try:
                from nakshatra.transits import calculate_transits

                transits = calculate_transits(chart)
            except Exception:
                pass

        if request.domain:
            pred = chart.get_predictions(domain=request.domain, transits=transits)
            data = {request.domain: pred.model_dump()}
        else:
            preds = chart.get_predictions(transits=transits)
            data = {k: v.model_dump() for k, v in preds.items()}

        return PredictResponse(
            data=data,
            meta={
                "ayanamsa": chart.ayanamsa.value,
                "domain": request.domain or "all",
                "transits_included": transits is not None,
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction calculation error: {str(e)}")


@app.post("/remedies", response_model=RemediesResponse, tags=["Remedies"])
async def remedies_endpoint(request: RemediesRequest) -> RemediesResponse:
    """
    Calculate dual-system classical remedies (Parashari + Lal Kitab Upayas)
    for afflicted, debilitated, combust, or dusthana-placed grahas in natal chart.
    """
    try:
        chart = _build_chart(request)
        transits = None
        if request.include_transits:
            try:
                from nakshatra.transits import calculate_transits

                transits = calculate_transits(chart)
            except Exception:
                pass

        report = chart.get_remedies(transits=transits)
        return RemediesResponse(
            data=report.model_dump(),
            meta={
                "ayanamsa": chart.ayanamsa.value,
                "transits_included": transits is not None,
                "total_afflictions": report.total_afflictions,
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Remedies calculation error: {str(e)}")


@app.post("/varshaphal", response_model=VarshaphalResponse, tags=["Varshaphal"])
async def varshaphal_endpoint(request: VarshaphalRequest) -> VarshaphalResponse:
    """
    Tajik Varshaphal (Annual / Barsha Fal) report.

    Casts the solar-return chart for ``target_year`` (Sun returns to its natal
    sidereal longitude) and synthesizes the Muntha, Varsheshwara (Year Lord),
    Sahams (sensitive points), and month-wise lords: the core Tajika annual
    horoscopy used for yearly prediction.
    """
    try:
        birth = BirthData(
            year=request.year,
            month=request.month,
            day=request.day,
            hour=request.hour,
            minute=request.minute,
            second=request.second,
            latitude=request.latitude,
            longitude=request.longitude,
            timezone=request.timezone,
            place_name=request.place_name,
        )
        report = calculate_varshaphal(
            birth,
            target_year=request.target_year,
            ayanamsa=request.ayanamsa,
            house_system=request.house_system,
        )
        return VarshaphalResponse(
            data=report,
            meta={
                "ayanamsa": request.ayanamsa.value,
                "house_system": request.house_system.value,
                "target_year": report.target_year,
                "completed_years": report.completed_years,
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Varshaphal calculation error: {str(e)}")


@app.post("/kalsarp", response_model=KalsarpResponse, tags=["Kalsarp"])
async def kalsarp_endpoint(request: KalsarpRequest) -> KalsarpResponse:
    """
    Kalsarp (Kalasarpa) Dosha analysis.

    Detects whether all seven classical Grahas are hemmed between Rahu and Ketu,
    classifies the dosha as Purna (Complete) or Ardh (Partial), and names one of
    twelve classical Kalsarp types by the Rahu–Ketu house axis.
    """
    try:
        chart = _build_chart(request)
        report = chart.get_kalsarp()
        return KalsarpResponse(
            data=report,
            meta={
                "ayanamsa": chart.ayanamsa.value,
                "house_system": chart.house_system.value,
                "has_kalsarp": report.has_kalsarp,
                "classification": report.classification,
                "kalsarp_type": report.kalsarp_type or "",
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Kalsarp calculation error: {str(e)}")


@app.get("/sapana-fal", tags=["Utilities"])
async def sapana_fal_endpoint(
    q: str | None = Query(None, description="Search keyword in English or Nepali"),
    category: str | None = Query(None, description="Category or polarity filter"),
) -> dict[str, Any]:
    """
    Classical Vedic / Nepali Sapana Fal (Dream Interpretation) lookup.
    """
    entries = search_sapana_fal(query=q, category=category)
    return {
        "success": True,
        "data": entries,
        "meta": {"count": len(entries), "query": q or "", "category": category or "all"},
    }


@app.post("/doshas", tags=["Doshas"])
async def doshas_endpoint(request: ChartRequest) -> dict[str, Any]:
    """
    Unified Dosha Analyzer: Mangalik (Kuja + cancellations), Sade Sati / Dhaiya, and Kalsarpa.
    """
    try:
        chart = _build_chart(request)
        report = analyze_all_doshas(chart)
        return {
            "success": True,
            "data": report,
            "meta": {
                "ayanamsa": chart.ayanamsa.value,
                "house_system": chart.house_system.value,
            },
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Dosha calculation error: {str(e)}")


@app.post("/dashas/extended", tags=["Dashas"])
async def extended_dashas_endpoint(request: ChartRequest) -> dict[str, Any]:
    """
            Extended Vedic Dasha systems: Yogini (36-year) and Tribhagi (40-year cycle, 3 cycles = 120 years).

        All returned timestamps use the birth place's local wall clock, matching Vimshottari output.
    """
    try:
        chart = _build_chart(request)
        moon = next((p for p in chart.planets if p.name == "Moon"), None)
        if moon is None:
            raise HTTPException(status_code=500, detail="Moon position unavailable")
        # Keep birth-local wall time: the dasha helpers format naive datetimes
        # and compare them as strings, so passing UTC shifted every displayed date.
        birth_local = datetime(
            request.year,
            request.month,
            request.day,
            request.hour,
            request.minute,
            request.second,
        )
        # Current-period pointers compare birth-local wall-clock strings, so
        # the reference "now" must also be the birth place's local time.
        reference_now = datetime.now(ZoneInfo(request.timezone))
        return {
            "success": True,
            "data": {
                "yogini": calculate_yogini_dasha(
                    moon.longitude, birth_local, reference_dt=reference_now
                ),
                "tribhagi_balanced": calculate_tribhagi_dasha(
                    moon.longitude, birth_local, mode="balanced", reference_dt=reference_now
                ),
                "tribhagi_unbalanced": calculate_tribhagi_dasha(
                    moon.longitude, birth_local, mode="unbalanced", reference_dt=reference_now
                ),
            },
            "meta": {
                "ayanamsa": chart.ayanamsa.value,
                "moon_longitude": round(moon.longitude, 4),
                "moon_nakshatra": moon.nakshatra,
                "time_basis": "birth_local",
                "timezone": request.timezone,
            },
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Extended dashas error: {str(e)}")


@app.post("/special-lagnas", response_model=SpecialLagnasResponse, tags=["Special Lagnas"])
async def special_lagnas_endpoint(request: SpecialLagnasRequest) -> SpecialLagnasResponse:
    """
    Special (Vishesha) Lagnas.

    Computes Arudha, Upapada, Indu, Bhrigu, Ghati, Sri and Karakamsha lagnas
   : classical Jaimini/Tajika ascendants used for perception, marriage,
    prosperity, karmic triggers, authority, fortune and soul-direction.
    """
    try:
        chart = _build_chart(request)
        report = chart.get_special_lagnas()
        return SpecialLagnasResponse(
            data=report,
            meta={
                "ayanamsa": chart.ayanamsa.value,
                "house_system": chart.house_system.value,
                "lagnas": [lagna.name for lagna in report.lagnas],
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Special lagnas calculation error: {str(e)}")


@app.post("/chakra", response_model=ChakraResponse, tags=["Chakra"])
async def chakra_endpoint(request: ChakraRequest) -> ChakraResponse:
    """
    Vedic chakra systems.

    Computes the Navatara Chakra (9 tara of each planet from the Janma
    nakshatra), Compound (Panchadha Maitri) relationships for every planet
    pair, and the Ghatchakra wheel: classical support analyses used alongside
    the birth chart.
    """
    try:
        chart = _build_chart(request)
        report = chart.get_chakra()
        return ChakraResponse(
            data=report,
            meta={
                "ayanamsa": chart.ayanamsa.value,
                "house_system": chart.house_system.value,
                "janma_nakshatra": report.janma_nakshatra,
                "navatara_count": len(report.navatara),
                "compound_pairs": len(report.compound_relationships),
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chakra calculation error: {str(e)}")


@app.post("/rashi-fal", response_model=RashiFalResponse, tags=["Rashi Fal"])
async def rashi_fal_endpoint(request: RashiFalRequest) -> RashiFalResponse:
    """
    Rashi Fal (Moon-sign / Chandra Lagna horoscope).

    Daily, monthly or yearly forecast read from transits relative to the
    natal Moon sign treated as House 1, with graha-wise house results,
    Double Transit detection and Sade Sati status.
    """
    try:
        from datetime import datetime

        ref_date = None
        if request.reference_date:
            ref_date = datetime.strptime(request.reference_date, "%Y-%m-%d")
        report = chart_get_rashi_fal_helper(
            request,
            period=request.period,
            reference_date=ref_date,
        )
        return RashiFalResponse(
            data=report,
            meta={
                "period": report.period,
                "reference_date": report.reference_date,
                "moon_sign": report.moon_sign,
                "overall_score": report.overall_score,
                "sade_sati_active": report.sade_sati_active,
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Rashi Fal calculation error: {str(e)}")


def chart_get_rashi_fal_helper(
    request: RashiFalRequest,
    period: str,
    reference_date: datetime | None,
) -> RashiFalReport:
    """Build chart and compute Rashi Fal."""
    from nakshatra.core import BirthData

    birth = BirthData(
        year=request.year,
        month=request.month,
        day=request.day,
        hour=request.hour,
        minute=request.minute,
        second=request.second,
        latitude=request.latitude,
        longitude=request.longitude,
        timezone=request.timezone,
        place_name=request.place_name,
    )

    return calculate_rashi_fal(
        birth,
        period=period,
        reference_date=reference_date,
        ayanamsa=request.ayanamsa,
        house_system=request.house_system,
    )


@app.post("/match/compatibility", response_model=CompatibilityResponse, tags=["Compatibility"])
async def calculate_compatibility_endpoint(
    request: CompatibilityRequest,
    format: str = Query("json", description="Output format: json, table"),
) -> CompatibilityResponse | Response:
    """Calculate 36-Point Ashtakoota and Kuja Dosha compatibility between Bride and Groom."""
    try:
        b_chart = _build_chart(request.bride)
        g_chart = _build_chart(request.groom)
        report = default_engine.compatibility(
            b_chart,
            g_chart,
            bride_name=request.bride_name,
            groom_name=request.groom_name,
        )
        if format == "table":
            return Response(content=report.to_table(), media_type="text/plain; charset=utf-8")
        return CompatibilityResponse(
            data=report,
            meta={
                "ayanamsa": request.bride.ayanamsa.value,
                "total_score": report.ashtakoota.total_score,
                "verdict": report.ashtakoota.verdict,
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Compatibility calculation error: {str(e)}")


@app.post("/muhurtha", response_model=MuhurthaResponse, tags=["Muhurtha"])
async def calculate_muhurtha_endpoint(
    request: MuhurthaRequest,
    format: str = Query("json", description="Output format: json, table"),
) -> MuhurthaResponse | Response:
    """Calculate Vedic Muhurtha, Horas, Choghadiyas, and Siddhi Yogas for a given time and place."""
    try:
        dt = datetime(
            request.year,
            request.month,
            request.day,
            request.hour,
            request.minute,
            request.second,
        )
        report = default_engine.muhurtha(
            dt,
            request.latitude,
            request.longitude,
            request.timezone,
            ayanamsa=request.ayanamsa,
        )
        if format == "table":
            return Response(content=report.to_table(), media_type="text/plain; charset=utf-8")
        return MuhurthaResponse(
            data=report,
            meta={
                "score": report.muhurtha_score,
                "verdict": report.verdict,
                "ayanamsa": request.ayanamsa.value,
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Muhurtha calculation error: {str(e)}")


@app.get("/muhurtha", response_model=MuhurthaResponse, tags=["Muhurtha"])
async def get_muhurtha_endpoint(
    year: int = Query(..., ge=1, le=3000),
    month: int = Query(..., ge=1, le=12),
    day: int = Query(..., ge=1, le=31),
    hour: int = Query(..., ge=0, le=23),
    minute: int = Query(..., ge=0, le=59),
    second: int = Query(0, ge=0, le=59),
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    timezone: str = Query(...),
    ayanamsa: Ayanamsa = Query(Ayanamsa.JHORA_LAHIRI),
    format: str = Query("json", description="Output format: json, table"),
) -> MuhurthaResponse | Response:
    """Calculate Vedic Muhurtha via GET query parameters."""
    req = MuhurthaRequest(
        year=year,
        month=month,
        day=day,
        hour=hour,
        minute=minute,
        second=second,
        latitude=latitude,
        longitude=longitude,
        timezone=timezone,
        ayanamsa=ayanamsa,
    )
    return await calculate_muhurtha_endpoint(req, format=format)


def _validate_safe_path(p: str | Path, name: str = "Path") -> Path:
    raw = str(p).strip()
    if not raw:
        raise HTTPException(status_code=400, detail=f"{name} cannot be empty")
    parts = Path(raw).parts
    if ".." in parts:
        raise HTTPException(status_code=400, detail=f"Path traversal detected in {name}")
    resolved = Path(raw).resolve()
    forbidden_roots = (
        Path("/etc"),
        Path("/proc"),
        Path("/sys"),
        Path("/dev"),
        Path("/root"),
        Path("/boot"),
        Path("/bin"),
        Path("/sbin"),
        Path("/usr"),
    )
    for forbidden in forbidden_roots:
        if resolved == forbidden or forbidden in resolved.parents:
            raise HTTPException(status_code=400, detail=f"Access to system path forbidden: {name}")
    forbidden_names = {".ssh", ".env", ".aws", ".gnupg", "id_rsa", "id_ed25519"}
    if any(part in forbidden_names for part in resolved.parts):
        raise HTTPException(status_code=400, detail=f"Access to sensitive path forbidden: {name}")
    return resolved


def _validate_index_dir(p: str | Path, name: str = "index_dir") -> Path:
    """Allowlist for RAG index directories (Task 13 step 8).

    ``_validate_safe_path`` rejects ``..`` and system roots but accepts
    any other absolute path, so a client could point ``index_dir`` at an
    arbitrary directory (e.g. another user's data). An index must now
    live under one of:
    - the server working directory (the deployed ``index`` directory),
    - a directory listed in ``RAG_INDEX_BASE_DIRS`` (``os.pathsep``-separated),
    - the OS temp directory (local tooling and tests ingest into tmp dirs).
    Anything else is a 400. Relative paths resolve under the working
    directory, so the web frontend's ``index_dir: "index"`` is unaffected.
    """
    resolved = _validate_safe_path(p, name)
    bases = [Path.cwd().resolve(), Path(tempfile.gettempdir()).resolve()]
    extra = os.environ.get("RAG_INDEX_BASE_DIRS", "")
    for base in extra.split(os.pathsep):
        base = base.strip()
        if base:
            bases.append(Path(base).resolve())
    if any(resolved == base or base in resolved.parents for base in bases):
        return resolved
    raise HTTPException(
        status_code=400,
        detail=f"{name} must be under the working directory, RAG_INDEX_BASE_DIRS, or the temp directory",
    )


def _require_rag_access(x_api_key: str | None, x_admin_key: str | None) -> None:
    """Optional API-key gate for /rag/ask and /rag/ask/stream (Task 13 step 8).

    Same pattern as /rag/ingest: the gate only enforces when a key is
    configured (``RAG_API_KEY``). When it is unset, the default today,
    requests are allowed, because the web frontend (``ConsultationView``
    via ``web/src/lib/api.ts``) sends no key at all: only
    ``Content-Type: application/json``, ``birth`` (never ``birth_context``),
    ``index_dir: "index"`` and ``language``. Enforcing a key while the
    frontend sends none would 401 every consultation, so turning this on
    requires shipping the frontend change first (send ``X-API-Key``),
    see the step-8 report. When ``RAG_API_KEY`` is set, either
    ``X-API-Key`` or ``X-Admin-Key`` matching it is accepted.
    """
    required = (os.environ.get("RAG_API_KEY") or "").strip()
    if not required:
        return
    required_bytes = required.encode("utf-8")
    api_ok = bool(x_api_key) and hmac.compare_digest(str(x_api_key).encode("utf-8"), required_bytes)
    admin_ok = bool(x_admin_key) and hmac.compare_digest(
        str(x_admin_key).encode("utf-8"), required_bytes
    )
    if not (api_ok or admin_ok):
        raise HTTPException(status_code=401, detail="Unauthorized: Invalid or missing X-API-Key")


@app.post("/rag/ingest", response_model=RAGIngestResponse, tags=["RAG"])
async def rag_ingest(
    request: RAGIngestRequest,
    x_admin_key: str | None = Header(None, alias="X-Admin-Key"),
) -> RAGIngestResponse:
    """
    Ingest a corpus directory into a searchable index.

    Reads works from corpus_dir (each work directory: meta.json with
    work/translator/license plus .txt/.md files), chunks the text, and
    writes the index to index_dir. Embedding vectors are built when
    sentence-transformers is installed; otherwise the index is BM25-only.
    """
    admin_key = (
        os.environ.get("ADMIN_API_KEY") or os.environ.get("NAKSHATRA_ADMIN_KEY") or ""
    ).strip()
    environment = os.environ.get("ENVIRONMENT", "").strip().lower()

    if admin_key:
        provided = (x_admin_key or "").strip()
        if not provided or not hmac.compare_digest(
            provided.encode("utf-8"), admin_key.encode("utf-8")
        ):
            raise HTTPException(
                status_code=401, detail="Unauthorized: Invalid or missing X-Admin-Key"
            )
    elif environment not in ("development", "dev", "test"):
        # Fail closed: without ADMIN_API_KEY, ingestion is allowed only in an
        # explicitly configured development or test environment.
        raise HTTPException(
            status_code=403,
            detail="Ingestion endpoint disabled. Set ADMIN_API_KEY on the server.",
        )

    _validate_safe_path(request.corpus_dir, "corpus_dir")
    _validate_index_dir(request.index_dir, "index_dir")

    try:
        result = _rag_service.ingest(request.corpus_dir, request.index_dir)
        return RAGIngestResponse(
            data=result,
            meta={
                "corpus_dir": request.corpus_dir,
                "index_dir": request.index_dir,
                "embeddings": _rag_service.embedder is not None,
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion error: {str(e)}")


def _client_ip_from_request(request: Request) -> str:
    # Guest quota keys use the real peer IP; client-supplied forwarded headers
    # are ignored unless the request came through a trusted proxy.
    return get_client_ip(request)


def get_tenant_context(
    request: Request,
    x_tenant_id: str | None = Header(None, alias="X-Tenant-Id"),
    x_api_key: str | None = Header(None, alias="X-API-Key"),
    authorization: str | None = Header(None),
) -> TenantContext:
    return default_tenant_registry.resolve_from_headers(
        host=request.headers.get("host"),
        x_tenant_id=x_tenant_id,
        x_api_key=x_api_key,
        authorization=authorization,
    )


def get_optional_user(
    tenant: TenantContext = Depends(get_tenant_context),
    authorization: str | None = Header(None),
) -> UserRecord | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization[7:].strip()
    claims = decode_access_token(token, expected_tenant_id=tenant.tenant_id)
    if not claims or not claims.get("sub"):
        return None
    from nakshatra import auth_store as auth_store_mod

    user = auth_store_mod.default_auth_store.get_user(
        str(claims["sub"]), tenant_id=tenant.tenant_id
    )
    if user is None:
        return None
    # Reject tokens issued before the last password reset or Google link.
    try:
        issued_at = float(claims.get("iat", 0) or 0)
    except (TypeError, ValueError):
        return None
    if user.tokens_valid_after and issued_at < user.tokens_valid_after:
        return None
    return user


def _subject_key_and_tier(
    http_request: Request, tenant: TenantContext, user: UserRecord | None
) -> tuple[str, str]:
    if user is not None:
        return f"{tenant.tenant_id}:user:{user.id}", user.tier
    return f"{tenant.tenant_id}:guest:{_client_ip_from_request(http_request)}", "guest"


def _stream_keepalive_sec() -> float:
    """Seconds between SSE keepalive comments while waiting for the next token."""
    try:
        return max(0.01, float(os.environ.get("AI_STREAM_KEEPALIVE_SEC", "15")))
    except ValueError:
        return 15.0


def _free_user_ip_daily_limit() -> int:
    """Per-IP daily AI cap for free signed-in accounts (blocks account farming)."""
    raw = os.environ.get("FREE_USER_IP_DAILY_LIMIT", str(_DEFAULT_FREE_USER_IP_DAILY_LIMIT))
    try:
        return max(0, int(raw))
    except ValueError:
        return _DEFAULT_FREE_USER_IP_DAILY_LIMIT


def _consume_ai_quota_or_429(
    http_request: Request, tenant: TenantContext, user: UserRecord | None
) -> UsageStatus:
    from nakshatra import auth_store as auth_store_mod

    store = auth_store_mod.default_auth_store
    subject_key, tier = _subject_key_and_tier(http_request, tenant, user)
    ok, status = store.consume_ai_quota(
        subject_key, tier  # type: ignore[arg-type]
    )
    if not ok:
        raise HTTPException(
            status_code=429,
            detail=(
                f"Daily AI consultation limit reached ({status.daily_limit}/day). "
                "Sign in or upgrade to Pro to continue."
            ),
        )
    if user is not None and user.tier == "free":
        # Free accounts are inexpensive to create, so count each network too:
        # registering many accounts must not multiply the free daily quota.
        ip_limit = _free_user_ip_daily_limit()
        if ip_limit > 0:
            ip_key = f"{tenant.tenant_id}:free-ip:{_client_ip_from_request(http_request)}"
            ip_ok, _ip_status = store.consume_ai_quota(ip_key, "free", limit=ip_limit)
            if not ip_ok:
                raise HTTPException(
                    status_code=429,
                    detail=(
                        f"Daily AI consultation limit reached for this network ({ip_limit}/day). "
                        "Please try again tomorrow."
                    ),
                )
    return status


class RegisterRequest(BaseModel):
    email: str = Field(..., max_length=254)
    password: str = Field(..., max_length=256)
    name: str = Field("", max_length=100)


class LoginRequest(BaseModel):
    email: str = Field(..., max_length=254)
    password: str = Field(..., max_length=256)


class GoogleAuthRequest(BaseModel):
    id_token: str = Field(..., max_length=8192)


@app.get("/tenant/me", tags=["Tenancy & Auth"])
def get_tenant_me(tenant: TenantContext = Depends(get_tenant_context)) -> dict[str, Any]:
    """Return safe public metadata for the active tenant (never includes secrets)."""
    return {
        "tenant_id": tenant.tenant_id,
        "display_name": tenant.config.display_name,
        "rpm_limit": tenant.config.rpm_limit,
        "daily_ai_limit": tenant.config.daily_ai_limit,
    }


@app.post("/auth/register", status_code=201, tags=["Tenancy & Auth"])
def auth_register(
    body: RegisterRequest,
    http_request: Request,
    tenant: TenantContext = Depends(get_tenant_context),
) -> dict[str, Any]:
    from nakshatra import auth_store as auth_store_mod

    try:
        user = auth_store_mod.default_auth_store.create_user(
            body.email, body.password, name=body.name, tenant_id=tenant.tenant_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    token = create_access_token(user)
    subject_key, tier = _subject_key_and_tier(http_request, tenant, user)
    usage = auth_store_mod.default_auth_store.get_usage_status(subject_key, tier)  # type: ignore[arg-type]
    return {"access_token": token, "user": user.model_dump(), "usage": usage.model_dump()}


@app.post("/auth/login", tags=["Tenancy & Auth"])
def auth_login(
    body: LoginRequest,
    http_request: Request,
    tenant: TenantContext = Depends(get_tenant_context),
) -> dict[str, Any]:
    from nakshatra import auth_store as auth_store_mod

    user = auth_store_mod.default_auth_store.authenticate_password(
        body.email, body.password, tenant_id=tenant.tenant_id
    )
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token(user)
    subject_key, tier = _subject_key_and_tier(http_request, tenant, user)
    usage = auth_store_mod.default_auth_store.get_usage_status(subject_key, tier)  # type: ignore[arg-type]
    return {"access_token": token, "user": user.model_dump(), "usage": usage.model_dump()}


@app.post("/auth/google", tags=["Tenancy & Auth"])
def auth_google(
    body: GoogleAuthRequest,
    http_request: Request,
    tenant: TenantContext = Depends(get_tenant_context),
) -> dict[str, Any]:
    from nakshatra import auth_store as auth_store_mod

    try:
        claims = verify_google_id_token(body.id_token)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    try:
        user = auth_store_mod.default_auth_store.upsert_google_user(
            email=claims["email"],
            name=claims["name"],
            google_sub=claims["sub"],
            tenant_id=tenant.tenant_id,
        )
    except ValueError as exc:
        message = str(exc)
        status_code = 409 if "different Google account" in message else 400
        raise HTTPException(status_code=status_code, detail=message) from exc
    token = create_access_token(user)
    subject_key, tier = _subject_key_and_tier(http_request, tenant, user)
    usage = auth_store_mod.default_auth_store.get_usage_status(subject_key, tier)  # type: ignore[arg-type]
    return {"access_token": token, "user": user.model_dump(), "usage": usage.model_dump()}


@app.get("/auth/me", tags=["Tenancy & Auth"])
def auth_me(
    http_request: Request,
    tenant: TenantContext = Depends(get_tenant_context),
    user: UserRecord | None = Depends(get_optional_user),
) -> dict[str, Any]:
    from nakshatra import auth_store as auth_store_mod

    subject_key, tier = _subject_key_and_tier(http_request, tenant, user)
    usage = auth_store_mod.default_auth_store.get_usage_status(subject_key, tier)  # type: ignore[arg-type]
    return {
        "user": user.model_dump() if user is not None else None,
        "usage": usage.model_dump(),
        "tenant": {
            "tenant_id": tenant.tenant_id,
            "display_name": tenant.config.display_name,
        },
    }


@app.get("/usage/me", tags=["Tenancy & Auth"])
def usage_me(
    http_request: Request,
    tenant: TenantContext = Depends(get_tenant_context),
    user: UserRecord | None = Depends(get_optional_user),
) -> UsageStatus:
    from nakshatra import auth_store as auth_store_mod

    subject_key, tier = _subject_key_and_tier(http_request, tenant, user)
    return auth_store_mod.default_auth_store.get_usage_status(subject_key, tier)  # type: ignore[arg-type]


class SaveChartRequest(BaseModel):
    label: str
    birth: dict[str, Any]


@app.get("/auth/charts", tags=["Tenancy & Auth"])
def list_user_charts(
    tenant: TenantContext = Depends(get_tenant_context),
    user: UserRecord | None = Depends(get_optional_user),
) -> dict[str, Any]:
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in required to view saved charts.")
    from nakshatra import auth_store as auth_store_mod

    charts = auth_store_mod.default_auth_store.list_saved_charts(
        user.id, tenant_id=tenant.tenant_id
    )
    return {"charts": [c.model_dump() for c in charts]}


@app.post("/auth/charts", status_code=201, tags=["Tenancy & Auth"])
def create_user_chart(
    body: SaveChartRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    user: UserRecord | None = Depends(get_optional_user),
) -> dict[str, Any]:
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in required to save charts.")
    from nakshatra import auth_store as auth_store_mod

    try:
        rec = auth_store_mod.default_auth_store.save_chart(
            user.id, body.label, body.birth, tenant_id=tenant.tenant_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return rec.model_dump()


@app.delete("/auth/charts/{chart_id}", tags=["Tenancy & Auth"])
def delete_user_chart(
    chart_id: str,
    tenant: TenantContext = Depends(get_tenant_context),
    user: UserRecord | None = Depends(get_optional_user),
) -> dict[str, Any]:
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in required.")
    from nakshatra import auth_store as auth_store_mod

    deleted = auth_store_mod.default_auth_store.delete_chart(
        user.id, chart_id, tenant_id=tenant.tenant_id
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Saved chart not found.")
    return {"success": True}


def _require_admin_key(x_admin_key: str | None) -> None:
    """Admin endpoints require X-Admin-Key matching ADMIN_API_KEY (or NAKSHATRA_ADMIN_KEY)."""
    admin_key = (os.environ.get("ADMIN_API_KEY") or os.environ.get("NAKSHATRA_ADMIN_KEY") or "").strip()
    if not admin_key:
        raise HTTPException(
            status_code=503,
            detail="Admin API is disabled. Set ADMIN_API_KEY on the server.",
        )
    if not x_admin_key or not hmac.compare_digest(x_admin_key, admin_key):
        raise HTTPException(status_code=401, detail="Unauthorized: Invalid or missing X-Admin-Key")


def _verify_standard_webhook(raw_body: bytes, headers: Any, secret: str) -> dict[str, Any]:
    """Verify a Standard Webhooks signature (Dodo Payments) with the standard library."""
    msg_id = str(headers.get("webhook-id") or "").strip()
    timestamp = str(headers.get("webhook-timestamp") or "").strip()
    signatures = str(headers.get("webhook-signature") or "").strip()
    if not msg_id or not timestamp or not signatures:
        raise HTTPException(status_code=401, detail="Missing webhook signature headers.")
    try:
        ts_value = int(timestamp)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Invalid webhook timestamp.") from exc
    if abs(time.time() - ts_value) > 300:
        raise HTTPException(
            status_code=401, detail="Webhook timestamp is outside the allowed window."
        )
    key = secret.strip()
    if key.startswith("whsec_"):
        key = key[len("whsec_"):]
    try:
        key_bytes = base64.b64decode(key, validate=True)
    except Exception:
        key_bytes = key.encode("utf-8")
    body_text = raw_body.decode("utf-8", errors="replace")
    signed = f"{msg_id}.{timestamp}.{body_text}".encode()
    expected = base64.b64encode(hmac.new(key_bytes, signed, hashlib.sha256).digest()).decode(
        "ascii"
    )
    provided = [
        part.split(",", 1)[1].strip()
        for part in signatures.split()
        if part.startswith("v1,") and "," in part
    ]
    if not any(hmac.compare_digest(expected, sig) for sig in provided):
        raise HTTPException(status_code=401, detail="Invalid webhook signature.")
    try:
        event = json.loads(body_text)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Invalid webhook JSON.") from exc
    if not isinstance(event, dict):
        raise HTTPException(status_code=400, detail="Invalid webhook payload.")
    return event


def _verify_stripe_webhook(raw_body: bytes, signature_header: str, secret: str) -> dict[str, Any]:
    """Verify a Stripe-Signature header (t=...,v1=...) against the raw body."""
    timestamp = ""
    provided: list[str] = []
    for part in signature_header.split(","):
        key, _, value = part.strip().partition("=")
        if key == "t":
            timestamp = value
        elif key == "v1" and value:
            provided.append(value)
    if not timestamp or not provided:
        raise HTTPException(status_code=401, detail="Missing Stripe signature.")
    try:
        ts_value = int(timestamp)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Invalid Stripe timestamp.") from exc
    if abs(time.time() - ts_value) > 300:
        raise HTTPException(
            status_code=401, detail="Stripe timestamp is outside the allowed window."
        )
    signed = timestamp.encode() + b"." + raw_body
    expected = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, sig) for sig in provided):
        raise HTTPException(status_code=401, detail="Invalid Stripe webhook signature.")
    try:
        event = json.loads(raw_body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=400, detail="Invalid webhook JSON.") from exc
    if not isinstance(event, dict):
        raise HTTPException(status_code=400, detail="Invalid webhook payload.")
    return event


def _resolve_billing_user(
    data: dict[str, Any],
    *,
    tenant_hint: str | None = None,
    user_hint: str | None = None,
    email: str | None = None,
) -> tuple[UserRecord, str] | None:
    """Match a billing event to a user by checkout session, metadata, or email."""
    from nakshatra import auth_store as auth_store_mod

    store = auth_store_mod.default_auth_store
    session_id = str(data.get("checkout_session_id") or "").strip()
    if session_id:
        checkout = store.get_checkout_session(session_id)
        if checkout:
            user = store.get_user(checkout["user_id"], tenant_id=checkout["tenant_id"])
            if user is not None:
                return user, checkout["tenant_id"]
    raw_meta = data.get("metadata")
    meta: dict[str, Any] = raw_meta if isinstance(raw_meta, dict) else {}
    uid = (user_hint or str(meta.get("user_id") or "")).strip()
    tid = (tenant_hint or str(meta.get("tenant_id") or "")).strip() or "default"
    if uid:
        user = store.get_user(uid, tenant_id=tid)
        if user is not None:
            return user, tid
    customer = data.get("customer")
    if not email and isinstance(customer, dict):
        email = str(customer.get("email") or "").strip()
    if not email:
        email = str(data.get("customer_email") or "").strip()
    if email:
        user = store.find_user_by_email(email)
        if user is not None:
            return user, user.tenant_id
    if isinstance(customer, str) and customer.strip():
        user = store.find_user_by_stripe_customer(customer.strip())
        if user is not None:
            return user, user.tenant_id
    return None


def _billing_tier_for_status(status: str) -> str | None:
    """Map a subscription status from Dodo or Stripe to a tier, or None to keep it."""
    value = status.strip().lower()
    if value in ("active", "trialing", "authenticated"):
        return "pro"
    if value in (
        "cancelled",
        "canceled",
        "expired",
        "on_hold",
        "paused",
        "failed",
        "unpaid",
        "incomplete_expired",
    ):
        return "free"
    return None


def _apply_billing_event(provider: str, event_type: str, data: dict[str, Any]) -> bool:
    """Activate or revoke Pro for a verified billing event. Returns True when handled."""
    from nakshatra import auth_store as auth_store_mod

    store = auth_store_mod.default_auth_store
    logger = logging.getLogger(__name__)
    raw_meta = data.get("metadata")
    meta: dict[str, Any] = raw_meta if isinstance(raw_meta, dict) else {}
    tenant_hint: str | None = None
    user_hint: str | None = None
    customer_id: str | None = None

    if provider == "stripe":
        ref = str(data.get("client_reference_id") or "")
        if ref and ":" in ref:
            tenant_hint, user_hint = ref.rsplit(":", 1)
        if not user_hint:
            user_hint = str(meta.get("user_id") or "") or None
        if not tenant_hint:
            tenant_hint = str(meta.get("tenant_id") or "") or None
        raw_customer = data.get("customer")
        if isinstance(raw_customer, str) and raw_customer.strip():
            customer_id = raw_customer.strip()

    activate = False
    revoke = False
    if provider == "dodo":
        if event_type in (
            "payment.succeeded",
            "subscription.active",
            "subscription.renewed",
            "subscription.reactivated",
            "subscription.unpaused",
        ):
            activate = True
        elif event_type == "subscription.cancelled":
            # A cancel scheduled for the next billing date keeps access until then.
            if bool(data.get("cancel_at_next_billing_date")):
                logger.info("Dodo subscription cancel is scheduled for period end; access kept")
                return True
            revoke = True
        elif event_type in (
            "subscription.expired",
            "subscription.on_hold",
            "subscription.paused",
            "subscription.failed",
        ):
            revoke = True
        elif event_type in ("subscription.updated", "subscription.plan_changed"):
            tier = _billing_tier_for_status(str(data.get("status") or ""))
            activate = tier == "pro"
            revoke = tier == "free"
        else:
            return False
    elif provider == "stripe":
        if event_type == "checkout.session.completed":
            payment_status = str(data.get("payment_status") or "paid").lower()
            if payment_status not in ("paid", "no_payment_required"):
                return False
            activate = True
        elif event_type in ("customer.subscription.created", "customer.subscription.updated"):
            tier = _billing_tier_for_status(str(data.get("status") or ""))
            if tier is None:
                return False
            activate = tier == "pro"
            revoke = tier == "free"
        elif event_type == "customer.subscription.deleted":
            revoke = True
        else:
            return False
    else:
        return False

    resolved = _resolve_billing_user(data, tenant_hint=tenant_hint, user_hint=user_hint)
    if resolved is None:
        logger.warning("Billing %s event %s: no matching user", provider, event_type)
        return False
    user, tenant_id = resolved
    if activate:
        store.set_user_tier(user.id, "pro", tenant_id=tenant_id, stripe_customer_id=customer_id)
        logger.info("Billing %s event %s: user %s activated Pro", provider, event_type, user.id)
    elif revoke:
        store.set_user_tier(user.id, "free", tenant_id=tenant_id)
        logger.info("Billing %s event %s: user %s set to Free", provider, event_type, user.id)
    else:
        return False
    return True


@app.post("/billing/checkout", tags=["Tenancy & Auth"])
def billing_checkout(
    tenant: TenantContext = Depends(get_tenant_context),
    user: UserRecord | None = Depends(get_optional_user),
) -> dict[str, Any]:
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in required before upgrading.")
    import httpx

    success_url = os.environ.get("BILLING_SUCCESS_URL", "http://localhost:3000/?upgraded=1")
    dodo_key = os.environ.get("DODO_PAYMENTS_API_KEY", "").strip()
    dodo_product_id = os.environ.get("DODO_PRODUCT_ID", "").strip()
    if dodo_key and dodo_product_id:
        dodo_env = os.environ.get("DODO_PAYMENTS_ENVIRONMENT", "test_mode").strip()
        dodo_base = (
            "https://live.dodopayments.com"
            if dodo_env == "live_mode"
            else "https://test.dodopayments.com"
        )
        resp = httpx.post(
            f"{dodo_base}/checkouts",
            headers={"Authorization": f"Bearer {dodo_key}"},
            json={
                "product_cart": [{"product_id": dodo_product_id, "quantity": 1}],
                "customer": {"email": user.email},
                "metadata": {"tenant_id": tenant.tenant_id, "user_id": str(user.id)},
                "return_url": success_url,
            },
            timeout=10.0,
        )
        if resp.status_code >= 400:
            raise HTTPException(status_code=502, detail="Unable to create Dodo checkout session.")
        payload = resp.json()
        session_id = str(payload.get("session_id") or "").strip()
        if session_id:
            from nakshatra import auth_store as auth_store_mod

            auth_store_mod.default_auth_store.save_checkout_session(
                session_id, tenant.tenant_id, user.id, "dodo"
            )
        return {"checkout_url": payload.get("checkout_url")}

    stripe_key = os.environ.get("STRIPE_SECRET_KEY", "").strip()
    price_id = os.environ.get("STRIPE_PRO_PRICE_ID", "").strip()
    if not stripe_key or not price_id:
        raise HTTPException(
            status_code=501,
            detail="Billing checkout is not configured yet on this server.",
        )

    cancel_url = os.environ.get("BILLING_CANCEL_URL", "http://localhost:3000/?upgrade_cancelled=1")
    resp = httpx.post(
        "https://api.stripe.com/v1/checkout/sessions",
        auth=(stripe_key, ""),
        data={
            "mode": "subscription",
            "line_items[0][price]": price_id,
            "line_items[0][quantity]": "1",
            "customer_email": user.email,
            "client_reference_id": f"{tenant.tenant_id}:{user.id}",
            "subscription_data[metadata][tenant_id]": tenant.tenant_id,
            "subscription_data[metadata][user_id]": str(user.id),
            "success_url": success_url,
            "cancel_url": cancel_url,
        },
        timeout=10.0,
    )
    if resp.status_code >= 400:
        raise HTTPException(status_code=502, detail="Unable to create checkout session.")
    payload = resp.json()
    session_id = str(payload.get("id") or "").strip()
    if session_id:
        from nakshatra import auth_store as auth_store_mod

        auth_store_mod.default_auth_store.save_checkout_session(
            session_id, tenant.tenant_id, user.id, "stripe"
        )
    return {"checkout_url": payload.get("url")}


@app.post("/billing/dodo-webhook", tags=["Tenancy & Auth"])
async def billing_dodo_webhook(request: Request) -> dict[str, bool]:
    """Activate or revoke Pro from a verified Dodo Payments webhook."""
    webhook_key = os.environ.get("DODO_PAYMENTS_WEBHOOK_KEY", "").strip()
    if not webhook_key:
        raise HTTPException(status_code=501, detail="Dodo webhook key is not configured.")
    raw_body = await request.body()
    event = _verify_standard_webhook(raw_body, request.headers, webhook_key)
    event_type = str(event.get("type") or "")
    raw_data = event.get("data")
    data: dict[str, Any] = raw_data if isinstance(raw_data, dict) else {}
    applied = _apply_billing_event("dodo", event_type, data)
    logging.getLogger(__name__).info("Dodo webhook %s verified (applied=%s)", event_type, applied)
    return {"received": True}


@app.post("/billing/stripe-webhook", tags=["Tenancy & Auth"])
async def billing_stripe_webhook(request: Request) -> dict[str, bool]:
    """Activate or revoke Pro from a verified Stripe webhook."""
    webhook_secret = os.environ.get("STRIPE_WEBHOOK_SECRET", "").strip()
    if not webhook_secret:
        raise HTTPException(status_code=501, detail="Stripe webhook secret is not configured.")
    raw_body = await request.body()
    signature = request.headers.get("stripe-signature", "")
    event = _verify_stripe_webhook(raw_body, signature, webhook_secret)
    event_type = str(event.get("type") or "")
    raw_data = event.get("data")
    raw_obj = raw_data.get("object") if isinstance(raw_data, dict) else None
    data: dict[str, Any] = raw_obj if isinstance(raw_obj, dict) else {}
    applied = _apply_billing_event("stripe", event_type, data)
    logging.getLogger(__name__).info("Stripe webhook %s verified (applied=%s)", event_type, applied)
    return {"received": True}


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., max_length=128)


def _send_reset_email_safely(to_email: str, reset_url: str) -> None:
    from nakshatra.emailer import send_password_reset_email

    try:
        send_password_reset_email(to_email, reset_url)
    except Exception as exc:
        logging.getLogger(__name__).warning(
            "Password reset email failed: %s", type(exc).__name__
        )


_PASSWORD_RESET_LOCK = threading.Lock()
_PASSWORD_RESET_LAST_SENT: dict[tuple[str, str], float] = {}


def _allow_password_reset_send(tenant_id: str, email: str) -> bool:
    """Rate-limit password reset emails per account to prevent email flooding."""
    try:
        cooldown = max(0.0, float(os.environ.get("PASSWORD_RESET_COOLDOWN_SEC", "60")))
    except ValueError:
        cooldown = 60.0
    if cooldown <= 0:
        return True
    key = (tenant_id, email.strip().lower())
    now = time.monotonic()
    with _PASSWORD_RESET_LOCK:
        last = _PASSWORD_RESET_LAST_SENT.get(key)
        if last is not None and (now - last) < cooldown:
            return False
        _PASSWORD_RESET_LAST_SENT[key] = now
        return True


@app.post("/auth/password/forgot", tags=["Tenancy & Auth"])
def auth_password_forgot(
    body: ForgotPasswordRequest,
    background: BackgroundTasks,
    tenant: TenantContext = Depends(get_tenant_context),
) -> dict[str, Any]:
    """Send a single-use password reset link. Gives the same reply for any email."""
    from nakshatra import auth_store as auth_store_mod
    from nakshatra.emailer import email_delivery_configured

    if not email_delivery_configured():
        raise HTTPException(
            status_code=503,
            detail="Password reset email is not set up on this server yet. Contact support.",
        )
    generic: dict[str, Any] = {
        "success": True,
        "message": "If an account exists for that email, a reset link is on its way.",
    }
    store = auth_store_mod.default_auth_store
    user = store.find_user_by_email(body.email, tenant_id=tenant.tenant_id)
    if user is None:
        return generic
    if not _allow_password_reset_send(tenant.tenant_id, user.email):
        return generic
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    store.create_password_reset(
        user.id, token_hash, time.time() + 1800, tenant_id=tenant.tenant_id
    )
    app_base = os.environ.get("APP_BASE_URL", "https://meronakshatra.tech").rstrip("/")
    reset_url = f"{app_base}/?reset_token={token}"
    background.add_task(_send_reset_email_safely, user.email, reset_url)
    return generic


@app.post("/auth/password/reset", tags=["Tenancy & Auth"])
def auth_password_reset(body: ResetPasswordRequest) -> dict[str, Any]:
    """Set a new password with a valid reset token."""
    from nakshatra import auth_store as auth_store_mod

    token_hash = hashlib.sha256(body.token.encode("utf-8")).hexdigest()
    try:
        updated = auth_store_mod.default_auth_store.consume_password_reset(
            token_hash, body.new_password
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(
            status_code=400,
            detail="This reset link is invalid or has expired. Request a new link.",
        )
    return {"success": True, "message": "Password updated. You can sign in now."}


class FeedbackRequest(BaseModel):
    message_id: str = Field(..., min_length=4, max_length=128)
    rating: Literal["up", "down"]
    model: str | None = Field(None, max_length=120)
    comment: str | None = Field(None, max_length=1000)


class AdminTierRequest(BaseModel):
    tier: Literal["free", "pro"]
    tenant_id: str = "default"


class AdminRoleRequest(BaseModel):
    role: Literal["client", "astrologer"]
    tenant_id: str = "default"


@app.post("/feedback", status_code=201, tags=["Consultation"])
def submit_feedback(
    body: FeedbackRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    user: UserRecord | None = Depends(get_optional_user),
) -> dict[str, Any]:
    """Store a thumbs up or down for one answer. No question or answer text is stored."""
    from nakshatra import auth_store as auth_store_mod

    store = auth_store_mod.default_auth_store
    message_id = body.message_id.strip()
    exists, owner_id = store.get_feedback_owner(message_id, tenant_id=tenant.tenant_id)
    if exists and owner_id is not None and (user is None or user.id != owner_id):
        raise HTTPException(
            status_code=403, detail="You can only change feedback for your own answer."
        )
    store.upsert_feedback(
        message_id,
        body.rating,
        tenant_id=tenant.tenant_id,
        user_id=user.id if user is not None else None,
        model=(body.model or "").strip()[:120] or None,
        comment=(body.comment or "").strip()[:1000] or None,
    )
    return {"success": True}


@app.delete("/feedback/{message_id}", tags=["Consultation"])
def delete_feedback(
    message_id: str,
    tenant: TenantContext = Depends(get_tenant_context),
    user: UserRecord | None = Depends(get_optional_user),
) -> dict[str, bool]:
    """Remove a feedback rating when the user clicks the same thumb again."""
    from nakshatra import auth_store as auth_store_mod

    store = auth_store_mod.default_auth_store
    limited_id = message_id[:128]
    exists, owner_id = store.get_feedback_owner(limited_id, tenant_id=tenant.tenant_id)
    if exists and owner_id is not None and (user is None or user.id != owner_id):
        raise HTTPException(
            status_code=403, detail="You can only remove feedback for your own answer."
        )
    deleted = store.delete_feedback(limited_id, tenant_id=tenant.tenant_id)
    return {"success": deleted}


@app.get("/admin/overview", tags=["Admin"])
def admin_overview(
    x_admin_key: str | None = Header(None, alias="X-Admin-Key"),
) -> dict[str, Any]:
    """Small dashboard summary for the admin page."""
    from nakshatra import auth_store as auth_store_mod

    _require_admin_key(x_admin_key)
    store = auth_store_mod.default_auth_store
    counts = store.count_users()
    return {
        "users_total": counts["total"],
        "users_free": counts["free"],
        "users_pro": counts["pro"],
        "ai_calls_today": store.ai_calls_today(),
        "feedback": store.feedback_counts(),
    }


@app.get("/admin/users", tags=["Admin"])
def admin_list_users(
    tenant_id: str | None = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    x_admin_key: str | None = Header(None, alias="X-Admin-Key"),
) -> dict[str, Any]:
    """List accounts with tier, role and today's AI consultation count."""
    from nakshatra import auth_store as auth_store_mod

    _require_admin_key(x_admin_key)
    users = auth_store_mod.default_auth_store.list_users_with_usage(
        tenant_id=tenant_id, limit=limit
    )
    return {"users": users}


@app.post("/admin/users/{user_id}/tier", tags=["Admin"])
def admin_set_user_tier(
    user_id: str,
    body: AdminTierRequest,
    x_admin_key: str | None = Header(None, alias="X-Admin-Key"),
) -> dict[str, Any]:
    """Set an account to free or pro without a payment (support and testing work)."""
    from nakshatra import auth_store as auth_store_mod

    _require_admin_key(x_admin_key)
    store = auth_store_mod.default_auth_store
    if not store.set_user_tier(user_id, body.tier, tenant_id=body.tenant_id):
        raise HTTPException(status_code=404, detail="User not found.")
    updated = store.get_user(user_id, tenant_id=body.tenant_id)
    return {"success": True, "user": updated.model_dump() if updated is not None else None}


@app.post("/admin/users/{user_id}/role", tags=["Admin"])
def admin_set_user_role(
    user_id: str,
    body: AdminRoleRequest,
    x_admin_key: str | None = Header(None, alias="X-Admin-Key"),
) -> dict[str, Any]:
    """Set an account role to client or astrologer."""
    from nakshatra import auth_store as auth_store_mod

    _require_admin_key(x_admin_key)
    store = auth_store_mod.default_auth_store
    try:
        changed = store.set_user_role(user_id, body.role, tenant_id=body.tenant_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not changed:
        raise HTTPException(status_code=404, detail="User not found.")
    updated = store.get_user(user_id, tenant_id=body.tenant_id)
    return {"success": True, "user": updated.model_dump() if updated is not None else None}


@app.get("/admin/feedback", tags=["Admin"])
def admin_list_feedback(
    tenant_id: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    x_admin_key: str | None = Header(None, alias="X-Admin-Key"),
) -> dict[str, Any]:
    """List recent thumbs feedback without question or answer text."""
    from nakshatra import auth_store as auth_store_mod

    _require_admin_key(x_admin_key)
    store = auth_store_mod.default_auth_store
    items = [f.model_dump() for f in store.list_feedback(tenant_id=tenant_id, limit=limit)]
    return {"feedback": items, "counts": store.feedback_counts(tenant_id=tenant_id)}


@app.post("/rag/ask", response_model=RAGAskResponse, tags=["RAG"])
def rag_ask(
    request: RAGAskRequest,
    http_request: Request,
    x_api_key: str | None = Header(None, alias="X-API-Key"),
    x_admin_key: str | None = Header(None, alias="X-Admin-Key"),
    tenant: TenantContext = Depends(get_tenant_context),
    user: UserRecord | None = Depends(get_optional_user),
) -> RAGAskResponse:
    """
    Answer a consultation question from the indexed corpus.

    Retrieves the most relevant corpus chunks (hybrid BM25 + dense
    ranking, RRF-fused, with Bhava/Karaka concept expansion) and
    synthesizes a cited answer. Provide `birth` to include natal
    chart context in the consultation.
    """
    # Task 13 step 8: trust-boundary checks run before the try/except
    # below so their HTTPExceptions are not converted to 500s.
    _require_rag_access(x_api_key, x_admin_key)
    _validate_index_dir(request.index_dir, "index_dir")
    birth_problems = validate_birth_context(request.birth_context)
    if birth_problems:
        raise HTTPException(
            status_code=400,
            detail="Invalid birth_context: " + "; ".join(birth_problems),
        )
    _consume_ai_quota_or_429(http_request, tenant, user)
    try:
        birth_context = None
        missing_parts: list[str] = []
        if request.birth_context is not None:
            birth_context = request.birth_context
        elif request.birth is not None:
            chart = _build_chart(request.birth)
            birth_context = chart.model_dump()
            missing_parts = _attach_chart_derived_context(chart, birth_context)
        chart_hash = compute_chart_hash(birth_context)
        merged_history = default_session_memory.get_merged_history(
            request.session_id,
            chart_hash,
            [m.model_dump() for m in request.chat_history],
            tenant_id=tenant.tenant_id,
        )
        t_start = time.perf_counter()
        answer, references = _rag_service.ask(
            request.question,
            index_dir=request.index_dir,
            top_k=request.top_k,
            birth_context=birth_context,
            language=request.language,
            ui_mode=request.ui_mode,
            chat_history=merged_history,
        )
        latency_ms = round((time.perf_counter() - t_start) * 1000.0, 1)
        retrieval_mode = _rag_service.retrieval_mode(request.index_dir)
        _ai_obs_logger.info(
            f"rag_ask provider={os.environ.get('AI_PROVIDER') or 'auto'} "
            f"model={answer.model} retrieval_mode={retrieval_mode} "
            f"retrieval_chunks={len(references)} citation_count={len(answer.citations)} "
            f"validation_valid={answer.validation.valid if answer.validation is not None else 'none'} "
            f"latency_ms={latency_ms:.1f} is_fallback={answer.model == 'fallback'}"
        )
        default_session_memory.append_turn(
            request.session_id,
            chart_hash,
            request.question,
            answer.answer,
            tenant_id=tenant.tenant_id,
        )
        meta: dict[str, Any] = {
            "index_dir": request.index_dir,
            "top_k": request.top_k,
            "model": answer.model,
            "retrieval_mode": retrieval_mode,
        }
        if missing_parts:
            meta["partial_context"] = missing_parts
        if getattr(answer, "fallback_reason", None):
            from nakshatra.ai.synthesize import AI_UNAVAILABLE_NOTICE

            meta["ai_notice"] = AI_UNAVAILABLE_NOTICE
            meta["fallback_reason"] = answer.fallback_reason
        return RAGAskResponse(
            data=answer,
            references=references,
            meta=meta,
        )
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG error: {str(e)}")


@app.post("/rag/ask/stream", tags=["RAG"])
async def rag_ask_stream(
    request: RAGAskRequest,
    http_request: Request,
    x_api_key: str | None = Header(None, alias="X-API-Key"),
    x_admin_key: str | None = Header(None, alias="X-Admin-Key"),
    tenant: TenantContext = Depends(get_tenant_context),
    user: UserRecord | None = Depends(get_optional_user),
) -> StreamingResponse:
    """
    Stream consultation answer token-by-token via Server-Sent Events (SSE).
    """
    # Task 13 step 8: same trust-boundary checks as /rag/ask, applied
    # before the stream starts so rejections surface as HTTP errors.
    _require_rag_access(x_api_key, x_admin_key)
    _validate_index_dir(request.index_dir, "index_dir")
    birth_problems = validate_birth_context(request.birth_context)
    if birth_problems:
        raise HTTPException(
            status_code=400,
            detail="Invalid birth_context: " + "; ".join(birth_problems),
        )
    _consume_ai_quota_or_429(http_request, tenant, user)
    birth_context = None
    if request.birth_context is not None:
        birth_context = request.birth_context
    elif request.birth is not None:
        chart = _build_chart(request.birth)
        birth_context = chart.model_dump()
        _attach_chart_derived_context(chart, birth_context)

    chart_hash = compute_chart_hash(birth_context)
    merged_history = default_session_memory.get_merged_history(
        request.session_id,
        chart_hash,
        [m.model_dump() for m in request.chat_history],
        tenant_id=tenant.tenant_id,
    )

    async def event_generator() -> AsyncIterator[str]:
        t_start = time.perf_counter()
        accumulated_tokens: list[str] = []
        turn_stored = False
        _stream_end = object()
        try:
            stream, references, synthesizer = await anyio.to_thread.run_sync(
                lambda: _rag_service.ask_stream(
                    request.question,
                    index_dir=request.index_dir,
                    top_k=request.top_k,
                    birth_context=birth_context,
                    language=request.language,
                    ui_mode=request.ui_mode,
                    chat_history=merged_history,
                )
            )
            ref_data = [
                {
                    "work": r.chunk.work,
                    "chapter": r.chunk.chapter,
                    "verse": r.chunk.verse,
                    "text": r.chunk.text,
                    "score": r.score,
                }
                for r in references
            ]
            model_name = getattr(synthesizer, "model", "synthesizer")
            init_payload = json.dumps(
                {
                    "type": "init",
                    "model": model_name,
                    "retrieval_mode": _rag_service.retrieval_mode(request.index_dir),
                    "references": ref_data,
                }
            )
            yield f"data: {init_payload}\n\n"

            # Pump the blocking LLM iterator on a worker thread so the SSE
            # response can send keepalive comments while the free shared AI
            # is still thinking. Without this, a slow first token can hit the
            # proxy idle timeout and the browser sees a dropped connection.
            keepalive_sec = _stream_keepalive_sec()
            token_queue: queue.Queue[tuple[str, Any]] = queue.Queue()

            def _pump_stream(iterator: Any = iter(stream)) -> None:
                try:
                    for item in iterator:
                        token_queue.put(("token", str(item)))
                except BaseException as exc:  # re-raised in the event loop
                    token_queue.put(("error", exc))
                finally:
                    token_queue.put(("end", None))

            threading.Thread(target=_pump_stream, daemon=True).start()
            while True:
                try:
                    kind, payload = await anyio.to_thread.run_sync(
                        token_queue.get, True, keepalive_sec
                    )
                except queue.Empty:
                    yield ": keepalive\n\n"
                    continue
                if kind == "end":
                    break
                if kind == "error":
                    raise payload
                token = str(payload)
                accumulated_tokens.append(token)
                token_payload = json.dumps({"type": "token", "token": token})
                yield f"data: {token_payload}\n\n"

            full_text = "".join(accumulated_tokens)
            from nakshatra.ai.synthesize import validate_stream_output

            final_model = getattr(synthesizer, "model", model_name)
            # A single LLMSynthesizer that fell back to the deterministic
            # reference list keeps its own model name; report it honestly.
            if getattr(synthesizer, "fallback_used", False):
                final_model = "fallback"
            cleaned_answer, citations, validation = validate_stream_output(
                full_text,
                references,
                birth_context,
                ui_mode=request.ui_mode,
                # Only the deterministic fallback is a reference list; an LLM
                # answer with no [n] markers cites nothing.
                fallback_all=(final_model == "fallback"),
                question=request.question,
                language=request.language,
            )
            default_session_memory.append_turn(
                request.session_id,
                chart_hash,
                request.question,
                cleaned_answer,
                tenant_id=tenant.tenant_id,
            )
            turn_stored = True
            citation_data = [
                {
                    "work": c.work,
                    "chapter": c.chapter,
                    "verse": c.verse,
                    "text": c.text,
                }
                for c in citations
            ]
            latency_ms = round((time.perf_counter() - t_start) * 1000.0, 1)
            _ai_obs_logger.info(
                f"rag_ask_stream provider={getattr(synthesizer, 'provider', 'fallback')} "
                f"model={final_model} retrieval_mode={_rag_service.retrieval_mode(request.index_dir)} "
                f"retrieval_chunks={len(references)} citation_count={len(citations)} "
                f"validation_valid={validation.valid} latency_ms={latency_ms:.1f} "
                f"is_fallback={final_model == 'fallback'}"
            )
            fallback_notice = None
            pop_notice = getattr(synthesizer, "pop_fallback_notice", None)
            if callable(pop_notice):
                fallback_notice = pop_notice()
            if fallback_notice:
                notice_payload = json.dumps(
                    {
                        "type": "notice",
                        "code": "ai_unavailable",
                        "message": fallback_notice,
                    }
                )
                yield f"data: {notice_payload}\n\n"
            done_payload = json.dumps(
                {
                    "type": "done",
                    "citations": citation_data,
                    "model": final_model,
                    "validation": validation.model_dump(),
                    "cleaned_answer": cleaned_answer,
                    "notice": fallback_notice,
                }
            )
            yield f"data: {done_payload}\n\n"
        except Exception as e:
            err_payload = json.dumps({"type": "error", "error": str(e)})
            yield f"data: {err_payload}\n\n"
            done_payload = json.dumps({"type": "done", "citations": [], "model": "fallback"})
            yield f"data: {done_payload}\n\n"
        finally:
            # S6: a client disconnect mid-stream (or any error after some
            # tokens) must not lose the turn; store what was streamed.
            if not turn_stored and accumulated_tokens:
                default_session_memory.append_turn(
                    request.session_id,
                    chart_hash,
                    request.question,
                    "".join(accumulated_tokens),
                    tenant_id=tenant.tenant_id,
                )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _explain_with_llm(prompt: str, birth_context: dict[str, Any] | None = None) -> str | None:
    """Ask the configured synthesizer to explain; None when unavailable.

    Used for Phase 7 explanations (remedy plan, muhurtha trade-offs,
    compatibility). Dates and scores always come from the engine; the LLM
    only writes prose. A fallback-model answer (or any failure) means the
    deterministic template is used instead.
    """
    try:
        synth = _rag_service.synthesizer
        ans = synth.synthesize(
            prompt, [], birth_context=birth_context, language="en", ui_mode="markdown"
        )
        text = (ans.answer or "").strip()
        if ans.model == "fallback" or len(text) < 40:
            return None
        return text
    except Exception:
        return None


class ProactiveAlertsRequest(BaseModel):
    birth: ChartRequest
    session_id: str | None = Field(None, max_length=_MAX_SESSION_ID_CHARS)


class RemedyPlanRequest(BaseModel):
    birth: ChartRequest
    session_id: str | None = Field(None, max_length=_MAX_SESSION_ID_CHARS)


class AlertsAcknowledgeRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=_MAX_SESSION_ID_CHARS)
    chart_hash: str = Field("default", max_length=_MAX_SESSION_ID_CHARS)
    snapshot: dict[str, Any]

    @field_validator("snapshot")
    @classmethod
    def validate_snapshot_size(cls, value: dict[str, Any]) -> dict[str, Any]:
        try:
            size = len(json.dumps(value, default=str).encode("utf-8"))
        except (TypeError, ValueError) as exc:
            raise ValueError("snapshot must be JSON serializable") from exc
        if size > _MAX_ACK_SNAPSHOT_BYTES:
            raise ValueError("snapshot is too large")
        return value


class MuhurthaFinderRequest(BaseModel):
    event_type: str = Field(..., min_length=1, max_length=100)
    start_date: str = Field(..., description="YYYY-MM-DD start date")
    days: int = Field(7, ge=1, le=30)
    birth: ChartRequest

    @field_validator("start_date")
    @classmethod
    def validate_start_date(cls, value: str) -> str:
        raw = value.strip()
        try:
            datetime.strptime(raw, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("start_date must be a valid date in YYYY-MM-DD format") from exc
        return raw


@app.post("/ai/alerts", tags=["AI Proactive"])
def ai_proactive_alerts(
    request: ProactiveAlertsRequest,
    tenant: TenantContext = Depends(get_tenant_context),
) -> dict[str, Any]:
    """Return engine-derived dasha and transit alerts for the active chart."""
    from nakshatra.ai.proactive import build_proactive_alerts

    chart = _build_chart(request.birth)
    transits = calculate_transits(chart)
    chart_hash = compute_chart_hash(chart.model_dump())
    data = build_proactive_alerts(
        chart,
        transits,
        session_id=request.session_id,
        chart_hash=chart_hash,
        tenant_id=tenant.tenant_id,
    )
    data["chart_hash"] = chart_hash
    return {"success": True, "data": data}


@app.post("/ai/alerts/acknowledge", tags=["AI Proactive"])
def ai_alerts_acknowledge(
    request: AlertsAcknowledgeRequest,
    tenant: TenantContext = Depends(get_tenant_context),
) -> dict[str, Any]:
    """Mark the current alert snapshot as seen (M9): future checks compare against it."""
    from nakshatra.ai.proactive import acknowledge_alerts

    return {
        "success": acknowledge_alerts(
            request.session_id,
            request.chart_hash,
            request.snapshot,
            tenant_id=tenant.tenant_id,
        ),
    }


@app.post("/ai/remedy-plan", tags=["AI Proactive"])
def ai_remedy_plan(
    request: RemedyPlanRequest,
    http_request: Request,
    x_api_key: str | None = Header(None, alias="X-API-Key"),
    x_admin_key: str | None = Header(None, alias="X-Admin-Key"),
    tenant: TenantContext = Depends(get_tenant_context),
    user: UserRecord | None = Depends(get_optional_user),
) -> dict[str, Any]:
    """Return a dated remedy plan anchored on the active Dasha calendar (M6).

    Saved per session when session_id is given; retrieve it later with
    GET /ai/remedy-plan.
    """
    from nakshatra.ai.proactive import build_remedy_plan, save_remedy_plan

    _require_rag_access(x_api_key, x_admin_key)
    _consume_ai_quota_or_429(http_request, tenant, user)
    chart = _build_chart(request.birth)
    transits = calculate_transits(chart)
    remedies = chart.get_remedies(transits=transits)
    plan = build_remedy_plan(
        chart, remedies, timezone=request.birth.timezone or "UTC"
    )
    if plan["steps"]:
        steps_text = "; ".join(
            f"{s['planet']} (house {s['house']}): {s['action']} | Seva: {s['seva']} | Avoid: {s['savdhani']} ({s['start_date']} to {s['end_date']})"
            for s in plan["steps"]
        )
        llm_text = _explain_with_llm(
            f"Explain ONLY these exact Lal Kitab remedy steps in 2-4 concise sentences for the user's chart. "
            f"Do NOT invent extra remedies, do NOT contradict Seva items, do NOT change dates, and do NOT ask for birth date/time/location (the chart is already provided). "
            f"Steps: {steps_text}. Current dasha: {plan['active_dasha']}.",
            birth_context=chart.model_dump(),
        )
        if llm_text:
            plan["explanation"] = llm_text
            plan["explanation_source"] = "llm"
    if request.session_id:
        chart_hash = compute_chart_hash(chart.model_dump())
        save_remedy_plan(
            request.session_id, chart_hash, plan, tenant_id=tenant.tenant_id
        )
    return {"success": True, "data": plan}


@app.get("/ai/remedy-plan", tags=["AI Proactive"])
def ai_remedy_plan_saved(
    session_id: str = Query(..., min_length=1, max_length=_MAX_SESSION_ID_CHARS),
    year: int = Query(..., ge=1, le=3000),
    month: int = Query(..., ge=1, le=12),
    day: int = Query(..., ge=1, le=31),
    hour: int = 0,
    minute: int = 0,
    latitude: float = 0.0,
    longitude: float = 0.0,
    timezone: str = "UTC",
    tenant: TenantContext = Depends(get_tenant_context),
) -> dict[str, Any]:
    """Return the remedy plan saved for this session and chart, if any."""
    from nakshatra.ai.proactive import get_remedy_plan

    chart_hash = compute_chart_hash(
        {
            "birth_data": {
                "year": year,
                "month": month,
                "day": day,
                "hour": hour,
                "minute": minute,
                "latitude": latitude,
                "longitude": longitude,
                "timezone": timezone,
            }
        }
    )
    plan = get_remedy_plan(session_id, chart_hash, tenant_id=tenant.tenant_id)
    return {"success": plan is not None, "data": plan}


@app.post("/ai/muhurtha-finder", tags=["AI Proactive"])
def ai_muhurtha_finder(
    request: MuhurthaFinderRequest,
    http_request: Request,
    x_api_key: str | None = Header(None, alias="X-API-Key"),
    x_admin_key: str | None = Header(None, alias="X-Admin-Key"),
    tenant: TenantContext = Depends(get_tenant_context),
    user: UserRecord | None = Depends(get_optional_user),
) -> dict[str, Any]:
    """Rank candidate Muhurtha windows across a date range with explanations."""
    from nakshatra.ai.proactive import find_best_muhurthas

    _require_rag_access(x_api_key, x_admin_key)
    _consume_ai_quota_or_429(http_request, tenant, user)
    birth_data = BirthData(
        year=request.birth.year,
        month=request.birth.month,
        day=request.birth.day,
        hour=request.birth.hour,
        minute=request.birth.minute,
        second=request.birth.second,
        latitude=request.birth.latitude,
        longitude=request.birth.longitude,
        timezone=request.birth.timezone,
        place_name=request.birth.place_name or "",
    )
    chart = _build_chart(request.birth)
    moon_nakshatra = getattr(chart.dashas, "birth_nakshatra", None) if chart.dashas else None
    try:
        result = find_best_muhurthas(
            request.event_type,
            request.start_date,
            request.days,
            birth_data,
            moon_nakshatra=moon_nakshatra,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    top = result["top_windows"]
    if top:
        windows_text = "; ".join(
            f"{w['date']} {w['time']} ({w['score']}/100, {w['verdict']}, "
            f"Tara Bala {w['tara_bala']}, Abhijit {w['abhijit_window']}, Rahu Kalam {w['rahu_kalam']})"
            for w in top
        )
        llm_text = _explain_with_llm(
            f"Compare these 3 best Muhurtha windows for {request.event_type} and explain "
            f"the trade-offs in plain English in 3-5 sentences. Recommend one window and "
            f"say what is given up by choosing it. Windows: {windows_text}."
        )
        if llm_text:
            result["trade_off_explanation"] = llm_text
            result["explanation_source"] = "llm"
    return {"success": True, "data": result}


@app.post("/ai/compatibility-explain", tags=["AI Proactive"])
def ai_compatibility_explain(
    request: CompatibilityRequest,
    http_request: Request,
    x_api_key: str | None = Header(None, alias="X-API-Key"),
    x_admin_key: str | None = Header(None, alias="X-Admin-Key"),
    tenant: TenantContext = Depends(get_tenant_context),
    user: UserRecord | None = Depends(get_optional_user),
) -> dict[str, Any]:
    """Explain Ashtakoota compatibility scores and koota mismatches in plain English."""
    from nakshatra.ai.proactive import explain_compatibility

    _require_rag_access(x_api_key, x_admin_key)
    _consume_ai_quota_or_429(http_request, tenant, user)
    b_chart = _build_chart(request.bride)
    g_chart = _build_chart(request.groom)
    report = default_engine.compatibility(
        b_chart,
        g_chart,
        bride_name=request.bride_name,
        groom_name=request.groom_name,
    )
    explained = explain_compatibility(report)
    matched_text = "; ".join(explained["matched_kootas"]) or "none"
    mismatched_text = "; ".join(explained["mismatched_kootas"]) or "none"
    llm_text = _explain_with_llm(
        f"Explain this Vedic compatibility result in plain English in 3-5 sentences. "
        f"Total score {explained['total_score']}/36, verdict {explained['verdict']}. "
        f"Matched kootas: {matched_text}. Mismatched kootas: {mismatched_text}. "
        f"Explain what the mismatches mean in practice."
    )
    if llm_text:
        explained["ai_explanation"] = llm_text
        explained["explanation_source"] = "llm"
    return {"success": True, "data": explained}


@app.get("/", tags=["System"])
async def root() -> dict:
    """Root endpoint with API info."""
    return {
        "name": "Nakshatra",
        "description": "The Science of Light - JSON API for birth charts, panchangas, and yogas",
        "version": "0.1.0",
        "license": "GNU Affero General Public License v3.0 (AGPL-3.0)",
        "ephemeris": "Swiss Ephemeris via mayaastrolib (pyswisseph)",
        "default_ayanamsa": "jhora_lahiri (Traditional Lahiri, Jagannatha Hora calibrated)",
        "default_house_system": "Whole Sign",
        "endpoints": {
            "POST /chart": (
                "Calculate birth chart (JSON body); ?format=table|markdown|csv|diagram for text"
            ),
            "GET /chart": "Calculate birth chart (query params); supports format param",
            "GET /chart/diagram": "South Indian ASCII chart diagram for a varga (D1, D9, D10, ...)",
            "GET /panchanga": "Calculate 5-limb Panchanga (query params); ?format=json|table",
            "POST /panchanga": "Calculate 5-limb Panchanga (JSON body); ?format=json|table",
            "GET /yogas": "Detect Vedic Yogas (query params); ?format=json|table|markdown",
            "POST /yogas": "Detect Vedic Yogas (JSON body); ?format=json|table|markdown",
            "POST /transits": "Calculate Gochar transits against a natal chart with Ashtakavarga Kakshas (JSON body)",
            "POST /match/compatibility": "Calculate 36-point Ashtakoota and Kuja Dosha relationship matching (JSON body)",
            "POST /muhurtha": "Calculate Vedic Muhurtha, Horas, Choghadiyas, and Siddhi Yogas (JSON body)",
            "GET /muhurtha": "Calculate Vedic Muhurtha (query params)",
            "POST /rag/ingest": "Ingest a corpus directory into a searchable index",
            "POST /rag/ask": "Answer a consultation question with cited corpus references",
            "GET /health": "Health check",
            "GET /docs": "Interactive API docs (Swagger UI)",
        },
    }


def main() -> None:
    """Run Nakshatra API server."""
    import uvicorn

    port = int(os.environ.get("PORT", 8004))
    host = os.environ.get("HOST", "0.0.0.0")
    uvicorn.run("nakshatra.api:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
