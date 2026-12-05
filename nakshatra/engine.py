"""Deep JyotishEngine facade unifying FastAPI and MCP calculation seams."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from nakshatra.compatibility import CompatibilityReport, calculate_compatibility
from nakshatra.core import (
    Ayanamsa,
    BirthData,
    ChartData,
    HouseSystem,
    calculate_chart,
)
from nakshatra.muhurtha import MuhurthaReport, calculate_muhurtha
from nakshatra.panchanga import PanchangaData, calculate_panchanga
from nakshatra.transits import TransitReport, calculate_transits
from nakshatra.yogas import YogaResult, detect_yogas


class JyotishEngine:
    """Single deterministic Jyotish facade with shared Ayanamsa & HouseSystem defaults."""

    def __init__(
        self,
        default_ayanamsa: Ayanamsa = Ayanamsa.JHORA_LAHIRI,
        default_house_system: HouseSystem = HouseSystem.WHOLE_SIGN,
    ) -> None:
        self.default_ayanamsa = default_ayanamsa
        self.default_house_system = default_house_system

    def natal_chart(
        self,
        birth: BirthData,
        *,
        ayanamsa: Ayanamsa | None = None,
        house_system: HouseSystem | None = None,
        target_date: datetime | None = None,
        include_dashas: bool = True,
        include_vargas: bool = True,
        include_ashtakavarga: bool = True,
        include_shadbala: bool = True,
        include_upagrahas: bool = True,
        include_transits: bool = True,
        include_panchanga: bool = True,
        include_yogas: bool = True,
    ) -> ChartData:
        """Calculate complete sidereal birth chart using shared engine defaults."""
        return calculate_chart(
            birth=birth,
            ayanamsa=ayanamsa or self.default_ayanamsa,
            house_system=house_system or self.default_house_system,
            target_date=target_date,
            include_dashas=include_dashas,
            include_vargas=include_vargas,
            include_ashtakavarga=include_ashtakavarga,
            include_shadbala=include_shadbala,
            include_upagrahas=include_upagrahas,
            include_transits=include_transits,
            include_panchanga=include_panchanga,
            include_yogas=include_yogas,
        )

    def panchanga(
        self,
        dt: datetime,
        latitude: float,
        longitude: float,
        timezone: str = "UTC",
        *,
        ayanamsa: Ayanamsa | None = None,
    ) -> PanchangaData:
        """Calculate 5-limb Panchanga for a given datetime and location."""
        return calculate_panchanga(
            dt,
            latitude,
            longitude,
            timezone,
            ayanamsa=ayanamsa or self.default_ayanamsa,
        )

    def compatibility(
        self,
        bride_birth: BirthData | ChartData,
        groom_birth: BirthData | ChartData,
        *,
        bride_name: str | None = "Bride",
        groom_name: str | None = "Groom",
        ayanamsa: Ayanamsa | None = None,
        house_system: HouseSystem | None = None,
    ) -> CompatibilityReport:
        """Compute 36-point Ashtakoota + Kuja Dosha compatibility."""
        bride_chart = (
            bride_birth
            if isinstance(bride_birth, ChartData)
            else self.natal_chart(
                bride_birth,
                ayanamsa=ayanamsa,
                house_system=house_system,
                include_dashas=False,
                include_vargas=True,
                include_ashtakavarga=False,
                include_shadbala=False,
                include_upagrahas=False,
                include_transits=False,
                include_panchanga=False,
                include_yogas=False,
            )
        )
        groom_chart = (
            groom_birth
            if isinstance(groom_birth, ChartData)
            else self.natal_chart(
                groom_birth,
                ayanamsa=ayanamsa,
                house_system=house_system,
                include_dashas=False,
                include_vargas=True,
                include_ashtakavarga=False,
                include_shadbala=False,
                include_upagrahas=False,
                include_transits=False,
                include_panchanga=False,
                include_yogas=False,
            )
        )
        return calculate_compatibility(
            bride_chart,
            groom_chart,
            bride_name=bride_name or "Bride",
            groom_name=groom_name or "Groom",
        )

    def transits(
        self,
        natal_chart: ChartData,
        *,
        transit_date: datetime | None = None,
        **kwargs: Any,
    ) -> TransitReport:
        """Calculate Gochara transits relative to a natal chart."""
        return calculate_transits(
            natal_chart,
            transit_date=transit_date,
            **kwargs,
        )

    def muhurtha(
        self,
        dt: datetime,
        latitude: float,
        longitude: float,
        timezone: str = "UTC",
        *,
        ayanamsa: Ayanamsa | None = None,
    ) -> MuhurthaReport:
        """Calculate daily Muhurtha, Horas, Choghadiya, and Rahu Kalam."""
        return calculate_muhurtha(
            dt,
            latitude,
            longitude,
            timezone,
            ayanamsa=ayanamsa or self.default_ayanamsa,
        )

    def yogas(self, natal_chart: ChartData) -> list[YogaResult]:
        """Detect classical Parashara Yogas in a natal chart."""
        return detect_yogas(natal_chart)


default_engine = JyotishEngine()
