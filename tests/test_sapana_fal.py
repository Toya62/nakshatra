"""Tests for classical Vedic / Nepali Sapana Fal (Dream Interpretation)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from nakshatra.api import app
from nakshatra.sapana_fal import search_sapana_fal


def test_search_sapana_fal_english_and_nepali():
    all_entries = search_sapana_fal()
    assert len(all_entries) >= 20

    snake = search_sapana_fal(query="snake")
    assert len(snake) >= 1
    assert any("Snake" in e["title_en"] for e in snake)

    nep = search_sapana_fal(query="सर्प")
    assert len(nep) >= 1
    assert any("सर्प" in e["title_ne"] for e in nep)


def test_search_sapana_fal_category_filter():
    auspicious = search_sapana_fal(category="auspicious")
    assert len(auspicious) >= 5
    assert all(e["polarity"] == "auspicious" for e in auspicious)


def test_sapana_fal_endpoint():
    client = TestClient(app)
    resp = client.get("/sapana-fal?q=water")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert len(body["data"]) >= 1
