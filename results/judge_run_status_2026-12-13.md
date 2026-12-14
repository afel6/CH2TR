# Live judge run status, 2026-12-13 to 14 (TST)

Counts only: no source, reference or candidate text and no item ids. The raw run rows stay local and
git-ignored under `outputs/judgments/`.

**Outcome (second post-deadline addendum): run 4 (`run_20261213T192551Z`) finished all three rounds at 00:13:44 TST on
Monday 14 December, after one resume (23:01:34), exit 0, 300 records. At the 23:00 deadline `main` was `f0ab93c`, with no κ;
the round-1 κ was the first post-deadline addendum (PR #26).** The pre-registered council Fleiss' κ of
`experiments/PROTOCOL.md` §6 cannot be computed with one judge (`council_fleiss_kappa` is `null` in
`results/kappa_report.json`; `docs/decisions.md:179`). Secondary statistics, FLORES+ devtest, n = 60, from
`results/kappa_report.json`: human-vs-LLM κ on the judge's final label 0.2749 (95% CI 0.1033 to 0.4465, observed agreement
po 0.4667, McHugh band warning (<0.60, McHugh 2012 rule of thumb)); the round-3 decision against the human label 0.328
(0.1268 to 0.5292); swap-remapped κ between rounds 1 and 2 0.3633 (0.1438 to 0.5829), with 14 of 60 position flips (23.33%)
and 57.52% of A/B votes for "A". The human labels come from one annotator and are blind monolingual Turkish preferences,
while the judge reads the Chinese source, so these κ are a sanity check, not bilingual calibration. The diagnostics stratum
is computed but not reported (team decision 2026-12-12). History: the round-1 κ, 0.3668 in `results/kappa_rounds_partial.json`,
rounded to 0.367 in the first addendum, was computed from a snapshot of round 1 while rounds 2 and 3 ran; the file now also holds
round 2 (0.3394) and round 3 (0.328). Rounds 1 and 3 showed every pair as A = DIRECT, B = PIVOT (round 2 swapped), so a
single round's κ mixes preference with position.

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
| `run_20261213T192551Z` | `v1-batch-terse` (5 items per call, only the non-text keys per item, no rationale) | 100 (the human-labelled items) | 10 workers; 6 call starts/min; SDK retries off; `CH2TR_NIM_MAX_TOKENS=8192`; `CH2TR_NIM_EXTRA_BODY` asking the model to skip its reasoning (thinking off; whether the model honoured it was not verified) | `2b2745c` | round 1: 10 of 100 by 22:28, still 10 at 22:39; resumed from its checkpoint at 23:01:34 (1 worker, 12 starts/min, SDK retries 2; config SHA-256 `22b734fe…` matched, so nothing changed and no completed row was judged again); round 1 complete at 23:23; rounds 2 and 3 complete at 00:13:44 TST on 14 Dec (300 rows in all) | stopped at 22:39 on HTTP 500 (`openai.InternalServerError`) after 3 attempts; resumed after the 23:00 deadline and completed all three rounds (exit 0) |

Smaller free NIM models were tried at 22:55–23:00 and returned no rows (`google/gemma-3-12b-it`: NotFound;
`meta/llama-3.1-8b-instruct`: APIStatusError; `z-ai/glm-5.3-flash`: no row in about 2.5 min, stopped). None is used
in any κ.

`v1-batch` is Raouf's emergency rate-limit adaptation (decided about 21:40): a deviation from the pre-registered
one-item-per-call protocol. Items in one call can influence each other, so any κ from it would be a `v1-batch` κ,
not a `v1` κ.

## Completion (14 December 2026)

- **Times (TST):** start 22:25:51 on 13 December; stopped at 22:39 on HTTP 500; one resume at 23:01:34 (1 worker, at
  most 12 call starts per minute, config SHA-256 `22b734fe…` unchanged); round 1 complete at 23:23; run finished at
  00:13:44 on 14 December, exit 0, status "complete" (`results/judgments_safe/run_20261213T192551Z.json`).
- **Records:** 300 (100 per round).
- **Retries counted by the runner:** 32, 23 and 38 for rounds 1, 2 and 3 (at most 3 attempts per call).
- **Calls:** the runner re-asks smaller batches when a reply is invalid or misses items.

| Round | Items in 5-item calls | In 2-item calls | Singly | Judge labels, devtest (`results/kappa_rounds_partial.json`) |
| --- | --- | --- | --- | --- |
| 1 | 70 | 22 | 8 | DIRECT 27, PIVOT 29, REVIEW 2, TIE 2 |
| 2 | 80 | 14 | 6 | DIRECT 19, PIVOT 38, REVIEW 2, TIE 1 |
| 3 | 75 | 12 | 13 | DIRECT 27, PIVOT 31, REVIEW 1, TIE 1 |

Final labels, devtest (n = 60, `results/kappa_report.json`): PIVOT 25, DIRECT 14, REVIEW 21; 25 of 60 need human review
(`results/review_queue.csv`). Human labels for comparison: PIVOT 28, DIRECT 18, TIE 14. These counts describe the judge, not
system quality.

## Third-judge attempts and the blinded round-1 judge (14 December 2026, exploratory)

After run 4 finished, other free NIM models were tried as a third judge on the same 100 items (round 1, `v1-batch-terse`,
5 items per call, 1 worker, at most 12 call starts per minute; a copy of `configs/judges.yaml` with only the NIM model
changed). Round-1 rows are counted in each run's partial round-1 file; times TST.

| Run | Model | Stop reason | Round-1 rows |
| --- | --- | --- | --- |
| `run_20261213T211530Z` (00:15) | `z-ai/glm-5.3-flash` | stopped by the attempt script after 480 s | 20 |
| `run_20261213T212515Z` (00:25) | `thinkingmachines/inkling-2-small` | stopped by the attempt script after 480 s | 5 |
| none (00:34) | `mistralai/mistral-large-4-1t-a52b` | refused by the runner's guard before any call (deprecated/shut-down free endpoint) | 0 |
| `run_20261213T213611Z` (00:36) | `nvidia/nemotron-3.5-lightning-30b-a3b` | stopped by the attempt script after 480 s | 15 |
| `run_20261213T214517Z` (00:45) | `minimaxai/minimax-m3.1-flash` | stopped by the attempt script after 480 s; resumed at about 02:12; complete at 03:11:50 (300 records, 100 per round; retries 0, 0 and 17 for rounds 1 to 3, resumed session only) | 55 at the stop, 100 after the resume |
| `run_20261213T215441Z` (00:54) | `stepfun-ai/step-5-preview` | stopped by the attempt script after 480 s | 20 |

The attempt log says "0 rows" for the five stopped runs, but the script looked for each new run directory before the
runner had created it and so never counted rows; the counts above come from the runs' own files. No κ comes from any
incomplete round.

A blinded Claude judge then judged round 1 of the same 100 items: `claude-opus-5-5` as 20 Claude Code subagents, one
5-item batch each, with the same rendered `v1-batch-terse` round-1 prompt text; 100 valid rows, 0 missing; verdicts A 28,
B 38, TIE 29, REVIEW 5. Its replies were hashed at 01:54:44, before any comparison. On the FLORES+ devtest pairs
(n = 60): human vs blinded Claude κ 0.425, human vs NIM round 1 0.3668, NIM vs Claude 0.3896, all in the warning band
(`results/kappa_inter_judge_exploratory.json`); the comparison uses round 1 of both judges (A = DIRECT, B = PIVOT for every pair).
Exploratory and post-deadline, the same model family as the coding assistant used to build the pipeline, one
Turkish-only annotator; it changes no council κ and no system comparison.
Method, blinding, limits and the attempts of 22:55–23:00: `results/third_judge_exploratory.md`.

The resumed minimax run is a second exploratory judge (a different model family, picked after the deadline). FLORES+
devtest, n = 60 (`results/exploratory_judges/minimax/kappa_report.json`): human vs its final label κ 0.2199 (kimi
0.2749), swap κ 0.6501 with 5 of 60 position flips (kimi 0.3633 and 14 of 60), 22 of 60 items needing review; round 1
against kimi 0.373 and against the blinded Claude judge 0.6226 (`inter_judge_vs_kimi.json`,
`inter_judge_vs_claude_blind.json` beside it). Less position-biased than kimi, no closer to the human; the kimi run
stays the reported one (`results/third_judge_exploratory.md`, section "Second exploratory judge").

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
- `CH2TR_SDK_MAX_RETRIES`: sets the provider SDK's own retries (default 6 in `src/ch2tr/judging/council.py`; set to 0, off, for the first sessions of runs 3 and 4 and to 2 for the run-4 resume at 23:01:34).
- `CH2TR_NIM_MAX_TOKENS` and `CH2TR_NIM_EXTRA_BODY`: set the NIM reply cap and extra request fields (run 4: 8192
  tokens, and a request to skip the model's reasoning).
- `scripts/06b_round_kappa.py`: per-round κ for runs with fewer than three rounds.
- Reply cap: the first 10-item batches produced no rows in about 10 minutes; with `max_tokens` 8192 and 5-item terse
  batches the first 10 rows landed in about 90 s, but throughput then fell back to the rate limit.

## Still open (owner: Raouf)

- The three-round κ is done (`results/kappa_report.json`).
- The pre-registered council Fleiss' κ needs a second council judge on the same items: `claude_judge`, which needs an
  `ANTHROPIC_API_KEY` (absent on the integration laptop).
- The other 200 test items were not judged.

The human labels are blind monolingual Turkish judgements, while the judge reads the Chinese source, so the
human-vs-judge κ is a sanity check, not bilingual calibration; the professor's request for Cohen's κ per
direction against independent bilingual judgements is not met in this submission. The diagnostics stratum is
computed but not reported (team decision 2026-12-12).
