"""Per-native Lal Kitab section built from the classical 108-upaya table.

The data lives in :mod:`nakshatra.lal_kitab_data` as
``LAL_KITAB_108_UPAYAS``, one entry per (planet, house) pair covering all
9 grahas across all 12 bhavas. Each entry carries the four classical
pillars: a practical household remedy, a symbolic action, inviolable
precautions, and creature service.

This module only looks up entries for the planets in the native's chart.
A body whose (planet, house) key is absent from the table is skipped
silently. No upaya is ever invented here.
"""

from __future__ import annotations

from typing import Any

try:
    from .lal_kitab_data import LAL_KITAB_108_UPAYAS
except ImportError:  # pragma: no cover - direct package import
    from nakshatra.lal_kitab_data import LAL_KITAB_108_UPAYAS

PLANET_ORDER: tuple[str, ...] = (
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


def _get(body: Any, field: str) -> Any:
    """Read ``field`` from an object attribute or a dict key."""
    if body is None:
        return None
    if isinstance(body, dict):
        return body.get(field)
    return getattr(body, field, None)


def build_lal_kitab_section(
    planets: list[Any],
    rahu: Any = None,
    ketu: Any = None,
) -> dict[str, Any]:
    """Build the Lal Kitab upaya section for one native.

    ``planets`` is a list of objects (or dicts) with ``name``, ``house``
    (1-12) and ``sign``. ``rahu`` and ``ketu`` are optional objects or
    dicts with the same shape; they are separate top-level fields in
    ChartData, not members of ``planets``.

    Returns ``{"upayas": [...]}`` with one entry per body that has a
    matching row in the classical table, ordered Sun, Moon, Mars,
    Mercury, Jupiter, Venus, Saturn, Rahu, Ketu. A body with no table
    row is skipped silently.
    """
    by_name: dict[str, Any] = {}
    for body in planets or []:
        name = _get(body, "name")
        if name is not None:
            by_name[str(name)] = body
    if rahu is not None:
        by_name["Rahu"] = rahu
    if ketu is not None:
        by_name["Ketu"] = ketu

    upayas: list[dict[str, Any]] = []
    for name in PLANET_ORDER:
        body = by_name.get(name)
        if body is None:
            continue
        house = _get(body, "house")
        if house is None:
            continue
        entry = LAL_KITAB_108_UPAYAS.get((name, int(house)))
        if entry is None:
            continue
        upayas.append(
            {
                "planet": name,
                "house": int(house),
                "sign": str(_get(body, "sign") or ""),
                "household": str(entry["household"]),
                "symbolic": str(entry["symbolic"]),
                "forbidden": [str(item) for item in entry["forbidden"]],
                "creature": str(entry["creature"]),
            }
        )

    return {"upayas": upayas}
