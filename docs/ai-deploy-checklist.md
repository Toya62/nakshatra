# Nakshatra AI Deploy & Observability Checklist

Date: 2026-12-07
Target branch: `feat/ai-consultation` (branched off `main` `5b9b1d2`)

## 1. Required & Optional Environment Variables

Verify on the target server before starting the API service:

- `AI_PROVIDER`: Provider override (`9router`, `huggingface`, `google`, `openai`, or unset for auto-priority).
- `OPENAI_BASE_URL`: Required when using 9router (`http://localhost:20128/v1` or deployed router URL). Without this, `AI_PROVIDER=9router` falls back to `api.openai.com` and fails.
- `OPENAI_MODEL`: Model name for 9router / OpenAI (e.g. `nakshatra-combo` or `gpt-4o-mini`).
- `GOOGLE_API_KEY` or `GEMINI_API_KEY`: Google AI Studio key for `gemini-3.8-flash` (never use an `AQ.` session token).
- `HF_API_KEY` (and optional `HF_MODEL`, `HF_BASE_URL`): Hugging Face Inference Endpoints key when evaluating or running `Qwen/Qwen2.5-72B-Instruct`.
- `EMBEDDING_MODEL`: Dense retrieval model name (default `intfloat/multilingual-e5-base`).
- `RAG_API_KEY`: Set if `/rag/*` endpoints should require `X-API-Key`; leave unset for public signed-out access.
- `RATE_LIMIT_PER_MINUTE`: Sliding-window IP rate limit (default `60`).

## 2. Corpus & Retrieval Index Verification

Confirm `index/` on the server contains:
- `corpus.jsonl`
- `records.json`
- `vectors.npy` (non-empty dense vectors when `sentence-transformers` is installed; `(0, 0)` triggers `bm25-only` mode)
- `manifest.json` matching:
  - `total_chunks`: `6690`
  - `total_files`: `11`
  - `embedding_model`: `intfloat/multilingual-e5-base`

## 3. Quality Metrics & Observability

Per-consultation logs (`nakshatra.ai.observability`) record without PII (no question text, no birth data):
- `provider`, `model`, `retrieval_mode`, `retrieval_chunks`, `citation_count`, `validation_valid`, `latency_ms`, `is_fallback`.

Target gates:
- Citation coverage: 100% of LLM answers with retrieved verses carry citations.
- Date accuracy: 100% of stated dates validated against Swiss Ephemeris / Dasha tree.
- Eval score: `pytest tests/test_golden_eval.py` and full `pytest tests/` pass with 0 failures.
