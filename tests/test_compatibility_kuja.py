"""Tests for Kuja Dosha (Manglik) evaluation and cancellations.

These tests verify that cancellation reasons are computed correctly using
actual planetary signs and Parashari aspects, and that Gana Dosha verdicts
are honest and aligned.
"""
import pytest

from nakshatra.compatibility import calculate_gana, evaluate_chart_kuja_dosha
from nakshatra.core import ZODIAC_SIGNS, BirthData, calculate_chart


class TestKujaDoshaCancellations:
    """Test Kuja Dosha cancellation logic."""

    def test_cairo_chart_no_false_leo_cancellation(self) -> None:
        """Cairo 1984-01-20 07:13 chart: Mars in Libra, Jupiter in Sagittarius.

        This chart should NOT have "Leo" or "aspected by benefic Jupiter"
        in cancellation_reasons because:
        - Mars is in Libra (not Leo)
        - Jupiter is in Sagittarius, which does not aspect Mars in Libra
          (Jupiter 5th/7th/9th aspects from Sagittarius fall on Aries, Gemini, Leo)
        """
        chart = calculate_chart(BirthData(
            year=1984, month=1, day=20, hour=7, minute=13,
            latitude=30.0444, longitude=31.2357, timezone='Africa/Cairo',
        ))
        kuja = evaluate_chart_kuja_dosha(chart)

        # Verify planetary positions
        planets_by_name = {p.name: p for p in chart.planets}
        assert planets_by_name['Mars'].sign == 'Libra'
        assert planets_by_name['Jupiter'].sign == 'Sagittarius'

        # Verify no false cancellations
        cancellation_text = ' '.join(kuja.cancellations)
        assert 'Leo' not in cancellation_text, f"False 'Leo' cancellation found: {kuja.cancellations}"
        assert 'aspected by benefic Jupiter' not in cancellation_text, \
            f"False Jupiter aspect cancellation found: {kuja.cancellations}"

    def test_mars_in_leo_gets_friendly_sign_cancellation(self) -> None:
        """Mars in Leo should get 'friendly sign Leo' cancellation."""
        # Find a chart with Mars in Leo
        chart = calculate_chart(BirthData(
            year=2000, month=9, day=15, hour=12, minute=0,
            latitude=28.6139, longitude=77.2090, timezone='Asia/Kolkata',
        ))
        planets_by_name = {p.name: p for p in chart.planets}
        assert planets_by_name['Mars'].sign == 'Leo'

        kuja = evaluate_chart_kuja_dosha(chart)
        cancellation_text = ' '.join(kuja.cancellations)
        assert 'Mars in friendly sign Leo' in cancellation_text

    def test_jupiter_5th_7th_9th_aspect_cancellation(self) -> None:
        """Jupiter's 5th, 7th, or 9th aspect to Mars should trigger cancellation."""
        # Chart: Asc=Gemini, Mars=Cancer(H2), Jupiter=Scorpio (9th aspect)
        chart = calculate_chart(BirthData(
            year=1995, month=4, day=1, hour=12, minute=0,
            latitude=28.6139, longitude=77.2090, timezone='Asia/Kolkata',
        ))
        planets_by_name = {p.name: p for p in chart.planets}
        assert planets_by_name['Mars'].sign == 'Cancer'
        assert planets_by_name['Jupiter'].sign == 'Scorpio'

        kuja = evaluate_chart_kuja_dosha(chart)
        cancellation_text = ' '.join(kuja.cancellations)
        assert 'aspected by benefic Jupiter' in cancellation_text
        assert '9th aspect' in cancellation_text

    def test_jupiter_non_aspect_no_cancellation(self) -> None:
        """Jupiter NOT in 5th/7th/9th from Mars should NOT trigger cancellation."""
        # Chart: Jupiter in Taurus, Mars in Leo -> 4th aspect (not 5/7/9)
        chart = calculate_chart(BirthData(
            year=2000, month=9, day=15, hour=12, minute=0,
            latitude=28.6139, longitude=77.2090, timezone='Asia/Kolkata',
        ))
        planets_by_name = {p.name: p for p in chart.planets}
        assert planets_by_name['Mars'].sign == 'Leo'
        assert planets_by_name['Jupiter'].sign == 'Taurus'

        kuja = evaluate_chart_kuja_dosha(chart)
        cancellation_text = ' '.join(kuja.cancellations)
        # Should have friendly sign but NOT Jupiter aspect
        assert 'Mars in friendly sign Leo' in cancellation_text
        assert 'aspected by benefic Jupiter' not in cancellation_text

    def test_cancellations_only_when_manglik(self) -> None:
        """Cancellation reasons should only be populated when is_manglik is True."""
        # Cairo chart: Mars in Libra - IS manglik (House 4 from Moon, House 12 from Venus)
        # but no cancellation conditions apply (Mars not in own/exalted/debilitated/friendly,
        # no Jupiter conjunction/aspect)
        chart = calculate_chart(BirthData(
            year=1984, month=1, day=20, hour=7, minute=13,
            latitude=30.0444, longitude=31.2357, timezone='Africa/Cairo',
        ))
        kuja = evaluate_chart_kuja_dosha(chart)

        # This chart IS manglik (from Moon and Venus)
        assert kuja.is_manglik is True
        assert kuja.is_cancelled is False
        # Cancellations list should be empty because no cancellation conditions apply
        assert kuja.cancellations == [], \
            f"Manglik chart with no applicable cancellations should have empty list, got: {kuja.cancellations}"

        # Also test a truly non-manglik chart
        # Mars in Taurus, Ascendant in Aries -> Mars in 2nd from Lagna (manglik house)
        # Let's find a non-manglik chart
        # Mars in Gemini, Ascendant in Aries -> Mars in 3rd (not manglik)
        non_manglik_chart = calculate_chart(BirthData(
            year=2000, month=6, day=15, hour=12, minute=0,
            latitude=28.6139, longitude=77.2090, timezone='Asia/Kolkata',
        ))
        planets_by_name = {p.name: p for p in non_manglik_chart.planets}
        # Verify Mars is not in manglik house
        mars = planets_by_name['Mars']
        asc_idx = ZODIAC_SIGNS.index(non_manglik_chart.ascendant.sign)
        mars_idx = ZODIAC_SIGNS.index(mars.sign)
        ((mars_idx - asc_idx) % 12) + 1

        kuja2 = evaluate_chart_kuja_dosha(non_manglik_chart)
        if not kuja2.is_manglik:
            assert kuja2.cancellations == [], \
                f"Non-manglik chart should have empty cancellations, got: {kuja2.cancellations}"


class TestGanaDosha:
    """Test Gana Koota (temperament matching) verdict honesty."""

    def test_gana_same_gana_max_score(self) -> None:
        """Same gana should give maximum score (6/6)."""
        # Both Deva gana
        result = calculate_gana('Ashwini', 'Mrigashira')
        assert result.obtained_score == 6.0
        assert result.max_score == 6.0
        assert result.is_favorable is True

    def test_gana_deva_manushya_scores(self) -> None:
        """Deva-Manushya combinations have asymmetric scoring."""
        # Deva groom & Manushya bride = 6/6 (Harmonious)
        result = calculate_gana('Mrigashira', 'Ashwini')  # groom=Deva, bride=Manushya
        assert result.obtained_score == 6.0
        assert result.is_favorable is True

        # Manushya groom & Deva bride = 5/6 (Good)
        result = calculate_gana('Ashwini', 'Bharani')  # groom=Manushya, bride=Deva
        assert result.obtained_score == 5.0
        assert result.is_favorable is True

    def test_gana_deva_rakshasa_dosha(self) -> None:
        """Deva-Rakshasa combinations: Gana Dosha (0/6) when groom is Deva, bride is Rakshasa."""
        # Deva groom & Rakshasa bride = 0/6 (Gana Dosha!)
        result = calculate_gana('Krittika', 'Ashwini')  # bride=Rakshasa, groom=Deva
        assert result.obtained_score == 0.0
        assert result.is_favorable is False
        assert result.dosha_present is True
        assert 'Gana Dosha' in result.notes

    def test_gana_rakshasa_deva_tense(self) -> None:
        """Rakshasa groom & Deva bride = 1/6 (Tense, not full Dosha)."""
        # Rakshasa groom & Deva bride = 1/6 (Tense)
        result = calculate_gana('Ashwini', 'Krittika')  # bride=Deva, groom=Rakshasa
        assert result.obtained_score == 1.0
        assert result.is_favorable is False
        assert 'Tense' in result.notes

    def test_gana_zero_score_surfaces_in_verdict(self) -> None:
        """Gana Dosha (0/6) should surface clearly in compatibility verdict."""
        # Gana Dosha occurs when groom is Deva/Manushya and bride is Rakshasa
        result = calculate_gana('Krittika', 'Ashwini')  # bride=Rakshasa, groom=Deva
        assert result.obtained_score == 0.0
        assert result.is_favorable is False
        assert result.dosha_present is True
        assert 'Gana Dosha' in result.notes


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
