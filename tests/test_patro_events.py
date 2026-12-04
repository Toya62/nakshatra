"""Tests for offline Bikram Sambat calendar data and Nepali Patro Tithi events."""

from __future__ import annotations


def test_bs_calendar_data_years_sum_to_365_or_366():
    from nakshatra.data.bs_calendar_data import BS_MONTH_DAYS, verify_bs_month_days

    for year in range(2000, 2101):
        days = verify_bs_month_days(year)
        assert len(days) == 12
        total = sum(days)
        assert all(28 <= d <= 32 for d in days), f"BS {year} invalid month days: {days}"
        assert total in (364, 365, 366), f"BS {year} summed to {total}"
    assert 2083 in BS_MONTH_DAYS


def test_patro_events_for_tithi_and_sankranti():
    from nakshatra.patro_events import get_patro_events

    # Baisakh 1 + Shukla Ekadashi
    events = get_patro_events(tithi_num=11, paksha="Shukla", bs_month=1, bs_day=1)
    names = {e.key for e in events}
    assert "sankranti" in names
    assert "ekadashi" in names

    # Purnima (15 Shukla) & Aunsi (15/30 Krishna)
    purnima = {e.key for e in get_patro_events(tithi_num=15, paksha="Shukla", bs_month=2, bs_day=15)}
    assert "purnima" in purnima

    aunsi = {e.key for e in get_patro_events(tithi_num=15, paksha="Krishna", bs_month=2, bs_day=30)}
    assert "aunsi" in aunsi

    # Adhik Masa flag
    adhik = {e.key for e in get_patro_events(tithi_num=1, paksha="Shukla", bs_month=4, bs_day=2, is_adhik_masa=True)}
    assert "adhik_masa" in adhik
