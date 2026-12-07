# Phase 0 Verification Notes

Date: 2026-12-07
Branch: `feat/ai-consultation` (off `main` `5b9b1d2`)
Target live site: `https://nakshatra-light.duckdns.org/api/py`
Test birth data: `1995-05-15 10:30:00 Asia/Kathmandu` (Kathmandu, Nepal, `27.7172, 85.3240`)

## 1. Live Reproduction Results

1. **Health check (`GET /api/py/health`)**:
   - Status: `healthy`, version `0.1.0`, `ephemeris`: `Swiss Ephemeris (pyswisseph) via mayaastrolib`, `default_ayanamsa`: `jhora_lahiri`.

2. **Career question (`POST /api/py/rag/ask/stream`, `"What does my Saturn period mean for my career?"`, `language="en"`)**:
   - `init` event: `model: "nakshatra-combo"`, **4 retrieved references** (`Phaladeepika 11.5`, `Phaladeepika 10.6`, `Hindu Science of the Future 8`, `Jaimini Upadesha Sutras 2.1`).
   - Token stream: **crashed before LLM output** and fell back to `FallbackSynthesizer` with notice:
     `*[Notice: 9router service temporarily unavailable (cannot access local variable 'had_content' where it is not associated with a value). Retrieved classical scriptural citations:]*`
   - Root cause verified in repo `nakshatra/ai/synthesize.py:819-834` (`_stream_openai`): `had_content = False` is assigned *after* `client.chat.completions.create(**kwargs)`. When `create()` raises an exception, `except Exception` checks `if had_content:`, raising `UnboundLocalError` and aborting candidate fallback.
   - `done` event: carries `citations` and `model` only; **no `validation` object**.

3. **Devanagari question (`POST /api/py/rag/ask/stream`, `"मेरो करियर कस्तो छ?"`, `language="en"`)**:
   - Even with `language="en"`, the live server returned a **Nepali Devanagari** fallback answer (`तपाईंको प्रश्न 'मेरो करियर कस्तो छ?' सम्बन्धी शास्त्रीय सन्दर्भहरू:...`), confirming Devanagari auto-detect is active on the live server.
   - Same `had_content` UnboundLocalError occurred on the LLM path.

## 2. Live Provider, Model, and Index State

- **Live provider / model**: Configured for 9router (`init` reports `model: "nakshatra-combo"`), but `LLMSynthesizer._stream_openai` failed with `UnboundLocalError` (`had_content`) before trying fallback candidates, degrading to `FallbackSynthesizer`.
- **Live index**: **Present and active**. Returning 4 relevant chunks from `Phaladeepika`, `Hindu Science of the Future`, `Jaimini Upadesha Sutras`, and `Vedic Classical Rules`. Local committed `index/manifest.json` has `6690` chunks across `11` files (`9` works).
- **Live env vars**: Direct SSH/container env inspection is not available from this local workspace; observed via HTTP API responses (`nakshatra-combo` model ID + active index retrieval).

## 3. Corrections / Discrepancies Noted Against Plan

- **Line-number / state corrections in `main` `5b9b1d2` vs plan**:
  - `web/src/components/ConsultationView.tsx` has `Ask` stream call at lines 307-314 and `9router` error-help around line 294.
  - Live site's `had_content` `UnboundLocalError` in `nakshatra/ai/synthesize.py:820` (`_stream_openai`) is a concrete bug blocking 9router candidate fallback on the stream path; we will fix it alongside Phase 1 streaming validation.
- **Golden eval baseline (`pytest tests/test_golden_eval.py -q`)**: `8 passed in 0.10s`.
