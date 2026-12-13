# Live judge run status, 2026-12-13 (TST)

Counts only: no source, reference or candidate text and no item ids. The raw run rows stay local and
git-ignored under `outputs/judgments/`.

**Outcome: the human-vs-judge κ was not computed on 2026-12-13, and no judge scores are reported.** No run
finished a round. Fleiss' κ across judges is not applicable (one judge).

## Set-up

- **Judge:** NVIDIA NIM `moonshotai/kimi-k3.1-pro`, temperature 0, three stateless rounds planned (round 2 swaps
  A and B, round 3 adds the reference). Single judge: Claude and Gemini were not run.
- **FLORES+ source file:** arrived at 20:56 from Almutesim (225,536 bytes, 300 rows), placed at the git-ignored
  `data/raw/test_300.jsonl` and matched the per-row hashes in `data/splits/test_300.ids.jsonl` on 300 of 300 rows.
  None of it is committed.
- **Rate limit:** the free-tier NIM key answered about one call at a time (about 70–220 s per single-item call) and
  returned HTTP 429 on concurrent calls.

## Runs

| Run | Prompt | Items in scope | Workers and pacing | Commit | Rows written | Stop reason |
| --- | --- | --- | --- | --- | --- | --- |
| `run_20261213T175917Z` | v1 | 300 | 1 worker; resumes with 48, 16 and 64 workers (64 paced at 30 starts/min) | `4bafd63` | round 1: 11 of 300; no round complete | stopped at 1 worker (too slow); each resume stopped on HTTP 429 (`openai.RateLimitError`) after 3 attempts |
| `run_20261213T183327Z` | v1 | 100 (the human-labelled items) | 1 worker | `90e6081` | round 1: 7 of 100; no round complete | stopped to switch to batching |
| `run_20261213T184623Z` | `v1-batch` (10 items per call) | 100 (the human-labelled items) | 3, then 10 concurrent calls; 6 call starts/min; SDK retries off | `5ac9b80` (then `708838f`, `2060d04` on resume) | round 1: 0 complete rows; no round complete | stopped at 22:25 on HTTP 500 (`openai.InternalServerError`) after 3 attempts |
| `run_20261213T192551Z` | `v1-batch-terse` (5 items per call, only the non-text keys per item, no rationale) | 100 (the human-labelled items) | 10 workers; 6 call starts/min; SDK retries off; `CH2TR_NIM_MAX_TOKENS=8192`; `CH2TR_NIM_EXTRA_BODY` asking the model to skip its reasoning (thinking off; whether the model honoured it was not verified) | `2b2745c` | round 1: 10 of 100 by 22:28, still 10 at 22:39; no round complete | stopped at 22:39 on HTTP 500 (`openai.InternalServerError`) after 3 attempts |

`v1-batch` is Raouf's emergency rate-limit adaptation (decided about 21:40): a deviation from the pre-registered
one-item-per-call protocol. Items in one call can influence each other, so any κ from it would be a `v1-batch` κ,
not a `v1` κ.

## Code added and tested on 2026-12-13 (branch `feat/kappa-results`)

- `--workers` (1 to 64): a thread pool with per-row checkpoint and resume, and output in item order.
- `--max-rpm`: paces call starts.
- Patient HTTP 429 back-off: 5–60 s waits within a 20-minute budget per item; a 429 wait is not counted as an
  attempt.
- Clean stop: a stopped run keeps its written rows and can be resumed.
- Prompt version `v1-batch`: the v1 text word for word inside a batch wrapper; strict JSON keyed by item id; every
  id is validated exactly once per round; invalid or missing items are asked again in halves, then one at a time.
- Prompt version `v1-batch-terse`: 5 items per call; the reply holds only the non-text keys per item, with no
  rationale.
- `CH2TR_SDK_MAX_RETRIES`: sets the provider SDK's own retries (off for runs 3 and 4).
- `CH2TR_NIM_MAX_TOKENS` and `CH2TR_NIM_EXTRA_BODY`: set the NIM reply cap and extra request fields (run 4: 8192
  tokens, and a request to skip the model's reasoning).
- `scripts/06b_round_kappa.py`: per-round κ for runs with fewer than three rounds.
- Reply cap: the first 10-item batches produced no rows in about 10 minutes; with `max_tokens` 8192 and 5-item terse
  batches the first 10 rows landed in about 90 s, but throughput then fell back to the rate limit.

## Next step to get κ (owner: Raouf)

1. Get more throughput: a NIM key or tier that allows concurrent calls, or an `ANTHROPIC_API_KEY` for the
   configured `claude_judge` (absent on the integration laptop).
2. Resume `run_20261213T184623Z` (or start a new run) with `scripts/05_run_judges.py`.
3. Run `scripts/06_compute_kappa.py --judgments-dir <run> --expected-ids outputs/judgments/labelled_100.ids.jsonl`
   for a complete run, or `scripts/06b_round_kappa.py` for a partial one.

The human labels are blind monolingual Turkish judgements, while the judge reads the Chinese source, so a
human-vs-judge κ would be a sanity check, not bilingual calibration; the professor's request for Cohen's κ per
direction against independent bilingual judgements is not met in this submission. The diagnostics stratum would be
computed but not reported (team decision 2026-12-12).
