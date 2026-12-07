# Retrieval Spot-Check (Phase 3, S2)

Date: 2026-12-07
Branch: `feat/ai-consultation` (tip `7dd43d25` at check time)
Index: 7,147 chunks, 11 files, `intfloat/multilingual-e5-base`

Method: the committed `index/corpus.jsonl` (7,147 lines) was loaded and run
through the real `HybridRetriever` from the branch, BM25 channel only
(`embedder=None`). The dense channel needs the e5 model downloaded, so the
dense spot-check still needs a live run; the dense floor itself is covered
by the isolated test `test_fix_s2_dense_floor_isolated` in
`tests/test_golden_eval.py`, which runs against the real retrieval code.

## 1. ConceptMap grounding

Every expansion term in `ConceptMap.CONCEPTS` was checked against the corpus
text. 8 terms never occur anywhere in the corpus; they are dead weight in
the expansion (harmless, since the other terms still match):

- career: `D10`, `Dashamsa`
- timing: `Timing of Events`
- health: `Roga Bhava`, `Ayur Bhava`, `Ayurveda`, `Prakriti`
- identity: `Prakriti`

All other expansion terms are present:

| concept | terms present |
|---|---|
| career | 10/12 |
| timing | 7/8 |
| marriage | 8/8 |
| wealth | 6/6 |
| health | 11/15 |
| children | 4/4 |
| education | 5/5 |
| travel | 5/5 |
| spirituality | 7/7 |
| remedies | 5/5 |
| identity | 9/10 |

`CONCEPTS` itself was left unchanged: trimming dead terms is optional
cleanup, not a correctness fix, and the map is covered by the existing
Phase 3 tests.

## 2. Ten-question spot-check (BM25 channel, top 1)

All 10 questions returned an on-topic top chunk. Nonsense control returned
zero chunks (`[]`), so the floor is engaged.

| # | question | top chunk | on-topic |
|---|---|---|---|
| 1 | What does my Saturn period mean for my career? | Phaladeepika 11.5, Timing of Professional Advancement and Career Milestones | yes |
| 2 | When will I get married? | Phaladeepika 10.6, Timing of Marriage via Vimshottari Dasha and Gochara Transits | yes |
| 3 | Tell me about my health and vitality | Ancient Hindu Astrology, The First House (Tanu Bhava) | yes |
| 4 | What are the remedies for Sade Sati? | Lal Kitab 1.1, General Principles of Lal Kitab Upayas | yes |
| 5 | What is Gajakesari Yoga? | BPHS 36.3-4, GAJAKESARI YOGA | yes |
| 6 | What does my 7th house say about my spouse? | Vedic Classical Rules 1.31, Jupiter in the 7th House (Kalatra Bhava) | yes |
| 7 | How is my financial stability this year? | Vedic Classical Rules 4.2, Pratyantardasha Micro-Timing | yes |
| 8 | Explain Neecha Bhanga Raj Yoga | Phaladeepika 6.10, Neechabhanga Raja Yoga Rules | yes |
| 9 | What business or profession suits my 10th house? | Phaladeepika 11.1, Karma Bhava Definition and Scope of Professional Destiny | yes |
| 10 | Give me a Lal Kitab remedy for my Saturn placement | Lal Kitab 1.1, General Principles of Lal Kitab Upayas | yes |

## 3. Dense floor calibration (from the branch code)

`DEFAULT_DENSE_FLOOR` is 0.837, calibrated on the 7,147-chunk index
(comment in `nakshatra/ai/retrieval.py`): nonsense tops 0.8154-0.8360,
on-topic 0.8489-0.8616. The calibration numbers themselves were not
re-measured here; they are claims in the code comment. The isolated test
proves the floor mechanism (a chunk at 0.80 cosine is excluded, a chunk
at 0.90 is admitted, BM25 held at zero overlap).

## 4. Still open

- Dense-channel spot-check with the real e5 model: same 10 questions,
  record top chunk and whether it beats the BM25 top chunk.
- Re-measure the floor calibration numbers on the live index.
