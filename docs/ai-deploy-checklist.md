# Nakshatra AI Deploy & Observability Checklist

Date: 2026-12-07
Target branch: `feat/ai-consultation` (branched off `main` `5b9b1d2ebd466d36aa343ac0fa81f05420bda9fc`)

## 1. Required & Optional Environment Variables

Verify on the target server before starting the API service:

- `AI_PROVIDER`: Provider override (`9router`, `huggingface`, `google`, `openai`, or unset for auto-priority).
- `OPENAI_BASE_URL`: Required when using 9router (`http://localhost:20128/v1` or deployed router URL). Without this, `AI_PROVIDER=9router` falls back to `api.openai.com` and fails.
- `OPENAI_MODEL`: Model name for 9router / OpenAI (e.g. `nakshatra-combo` or `gpt-4o-mini`).
- `GOOGLE_API_KEY` or `GEMINI_API_KEY`: Google AI Studio key for `gemini-3.8-flash` (never use an `AQ.` session token).
- `HF_API_KEY` (and optional `HF_MODEL`, `HF_BASE_URL`): Hugging Face Inference Endpoints key when evaluating or running `Qwen/Qwen2.5-72B-Instruct`. Setting this key alone does NOT enable Hugging Face; `AI_PROVIDER=huggingface` is required (M1 gate). Without it, Google/OpenAI keep priority.
- `AI_FALLBACK_MODELS`: comma-separated list of fallback model ids tried by an OpenAI-compatible provider after the primary model fails (e.g. `gemini/gemini-3.5-flash-lite,gemini/gemini-3-flash-preview`).
- `EMBEDDING_MODEL`: Dense retrieval model name (default `intfloat/multilingual-e5-base`).
- `RAG_API_KEY`: Set if `/rag/*` endpoints should require `X-API-Key`; leave unset for public signed-out access.
- `RATE_LIMIT_PER_MINUTE`: Sliding-window IP rate limit (default `60`).

## 2. Corpus & Retrieval Index Verification

Confirm `index/` on the server contains:
- `corpus.jsonl`
- `records.json`
- `vectors.npy` (non-empty dense vectors when `sentence-transformers` is installed; `(0, 0)` triggers `bm25-only` mode; a never-loaded index reports `not-loaded`)
- `manifest.json` matching:
  - `total_chunks`: `7147`
  - `total_files`: `11`
  - `embedding_model`: `intfloat/multilingual-e5-base`

## 3. Quality Metrics & Observability

Per-consultation logs (`nakshatra.ai.observability`) record without PII (no question text, no birth data):
- `provider`, `model`, `retrieval_mode`, `retrieval_chunks`, `citation_count`, `validation_valid`, `latency_ms`, `is_fallback`.

Measured numbers (not targets): no live quality numbers exist yet. After the
first live run, measure with `python scripts/ai_quality_report.py <server log file>`
and record the output here; do not present the targets below as results.

Target gates:
- Citation coverage: 100% of LLM answers with retrieved verses carry citations.
- Date accuracy: 100% of stated dates validated against Swiss Ephemeris / Dasha tree.
- Eval score: `pytest tests/test_golden_eval.py` and full `pytest tests/` pass with 0 failures.

Model comparison: run `python -m nakshatra.ai.eval.runner` (needs provider keys)
and read the winner from `docs/ai-model-eval-report.md`. No winner is named
until that report is produced from a real run.

Logging implementation: `nakshatra/api.py`, `_ai_obs_logger =
logging.getLogger("nakshatra.ai.observability")`; the non-stream and stream
`/rag/ask` handlers log provider, model, retrieval mode, retrieval chunks,
citation count, validation valid, latency ms and fallback flag. No question
text or birth data is logged.
