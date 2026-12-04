"""Nepali Patro Tithi, Sankranti, and Adhik Masa event engine."""

from __future__ import annotations

from pydantic import BaseModel


class PatroEvent(BaseModel):
    """Canonical Nepali Patrika lunar/solar observance."""

    key: str
    name_en: str
    name_ne: str
    category: str  # "lunar" | "solar" | "intercalary"


def get_patro_events(
    *,
    tithi_num: int,
    paksha: str,
    bs_month: int,
    bs_day: int,
    is_adhik_masa: bool = False,
) -> list[PatroEvent]:
    """Compute Nepali Patro observances from Tithi, Paksha, and BS date."""
    events: list[PatroEvent] = []
    norm_paksha = paksha.strip().lower()

    if bs_day == 1:
        events.append(
            PatroEvent(
                key="sankranti",
                name_en="Sankranti (Solar Month Ingress)",
                name_ne="सङ्क्रान्ति",
                category="solar",
            )
        )
        if bs_month == 1:
            events.append(
                PatroEvent(
                    key="nava_barsha",
                    name_en="Nepali New Year (Baisakh 1)",
                    name_ne="नव वर्ष (वैशाख १)",
                    category="solar",
                )
            )

    if tithi_num == 11:
        events.append(
            PatroEvent(
                key="ekadashi",
                name_en="Ekadashi Vrata",
                name_ne="एकादशी व्रत",
                category="lunar",
            )
        )
    elif tithi_num == 13:
        events.append(
            PatroEvent(
                key="pradosha",
                name_en="Pradosha Vrata",
                name_ne="प्रदोष व्रत",
                category="lunar",
            )
        )
    elif tithi_num == 4 and norm_paksha == "krishna":
        events.append(
            PatroEvent(
                key="sankashti_chaturthi",
                name_en="Sankashti Chaturthi",
                name_ne="सङ्कष्टी चतुर्थी",
                category="lunar",
            )
        )
    elif tithi_num == 15 and norm_paksha == "shukla":
        events.append(
            PatroEvent(
                key="purnima",
                name_en="Purnima (Full Moon)",
                name_ne="पूर्णिमा",
                category="lunar",
            )
        )
    elif tithi_num in (15, 30) and norm_paksha == "krishna":
        events.append(
            PatroEvent(
                key="aunsi",
                name_en="Aunsi / Amavasya (New Moon)",
                name_ne="औँसी (अमावस्या)",
                category="lunar",
            )
        )

    if is_adhik_masa:
        events.append(
            PatroEvent(
                key="adhik_masa",
                name_en="Adhik Masa (Purushottama Month)",
                name_ne="अधिक मास (पुरुषोत्तम मास)",
                category="intercalary",
            )
        )

    return events
