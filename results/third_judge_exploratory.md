# Exploratory blinded third judge, round 1 (post-deadline, 14 December 2026)

Counts, κ values and hashes only: no source, reference or candidate text and no item ids. The judge inputs, prompts,
replies and judgment rows stay local and git-ignored under `outputs/judgments/` (FLORES+ data-use rule,
`docs/decisions.md`, 2026-12-08).

**Read this first.** This is an exploratory addendum made after the 23:00 deadline on 13 December 2026. It covers
round 1 only (one A/B order), the 60 FLORES+ devtest pairs, and one Turkish-only annotator. Judge B is a Claude model
(`claude-opus-5-5`), the same model family as the coding assistant (Claude Code, Opus 5.5) used to build this judging
pipeline. It changes no council κ and no system comparison. The pre-registered council statistic, the council Fleiss' κ
of `experiments/PROTOCOL.md` §6, is still undefined (`council_fleiss_kappa` is `null` in `results/kappa_report.json`),
and the pairwise κ below is not that statistic or the §6 pairwise κ (see [Limits](#limits)).

## Judges compared

| | Judge A | Judge B |
| --- | --- | --- |
| Name in the runs | `nim_judge` | `claude_blind_judge` |
| Model | NVIDIA NIM `moonshotai/kimi-k3.1-pro`, temperature 0 | `claude-opus-5-5`, run as 20 Claude Code workflow subagents (workflow run `wf_69fc9442-61a`), sampling not controllable |
| Run | `run_20261213T192551Z`, round 1 (code commit `2b2745c`) | `run_r1` (local `outputs/judgments/blind_judge_r1/run_r1/`) |
| Prompt | `v1-batch-terse`, 5 items per call | the same rendered `v1-batch-terse` round-1 text, 5 items per subagent |
| Input | SHA-256 `da5a6d929f3f…0ec4` (`input_file_sha256` in `results/judgments_safe/run_20261213T192551Z.json`) | the same file, same SHA-256 (`input_sha256` in the local `batches.json`) |
| Round-1 order | A = DIRECT, B = PIVOT | A = DIRECT, B = PIVOT |
| Calls | the runner re-asks smaller batches when a reply is invalid or misses items: 70 items in 5-item calls, 22 in 2-item calls, 8 singly; 32 retries counted (`batch_size` of the round-1 rows and `retry_counts`, same JSON) | 20 replies, one per 5-item batch, each asked once; 100 valid rows, 0 missing (local run manifest) |

Source of the judge A and B metadata in the κ file: `judge_a` and `judge_b` in
`results/kappa_inter_judge_exploratory.json`.

## Results: FLORES+ devtest, round 1, n = 60

All values from `results/kappa_inter_judge_exploratory.json` (`strata.flores_devtest`), written by
`scripts/06c_inter_judge_kappa.py` at `generated_at` 2026-12-13T22:55:30Z (01:55:30 TST on 14 December). Both runs
judged the same items (`ids_only_in_a` 0, `ids_only_in_b` 0).

| Pair | Cohen's κ | 95% CI | Observed agreement po | Band | JSON key |
| --- | --- | --- | --- | --- | --- |
| Human vs judge A (NIM) | 0.3668 | 0.1705 to 0.563 | 0.6 | warning (<0.60, McHugh 2012 rule of thumb) | `human_vs_a` |
| Human vs judge B (blinded Claude) | 0.425 | 0.2405 to 0.6095 | 0.6167 | warning (<0.60, McHugh 2012 rule of thumb) | `human_vs_b` |
| Judge A vs judge B | 0.3896 | 0.2004 to 0.5787 | 0.6 | warning (<0.60, McHugh 2012 rule of thumb) | `a_vs_b` |

Human vs judge A equals the round-1 value of `scripts/06b_round_kappa.py` in `results/kappa_rounds_partial.json`
(0.3668). The diagnostics stratum is computed in the same file but flagged `reported: false` and is not reported
(team decision 2026-12-12).

Label counts on the same 60 pairs:

| Labels | DIRECT | PIVOT | TIE | REVIEW | Source |
| --- | --- | --- | --- | --- | --- |
| Human (one annotator) | 18 | 28 | 14 | 0 | `results/human_blind_reconstruction.json` (`summary.devtest_60.system_verdicts`) |
| Judge A, round 1 | 27 | 29 | 2 | 2 | `results/kappa_inter_judge_exploratory.json` (`judge_label_counts.a`) |
| Judge B, round 1 | 20 | 23 | 14 | 3 | `results/kappa_inter_judge_exploratory.json` (`judge_label_counts.b`) |

Over all 100 judged items, judge B's round-1 verdicts were A 28, B 38, TIE 29, REVIEW 5 (printed by `06d collect`; the
judgment rows are not committed), against TIE 6 of 100 for judge A in round 1 (`r1_council` in
`results/judgments_safe/run_20261213T192551Z.json`).

**Reading.** All three κ are in the warning band. The three intervals overlap widely, so n = 60 cannot tell which
judge agrees better with the annotator, and the two LLM judges agree with each other (0.3896) no more than each agrees
with the human. Judge B gives TIE far more often than judge A. No system comparison rests on either judge, and their
DIRECT and PIVOT counts are not evidence for either route. The human labels are blind monolingual Turkish judgements,
while both judges read the Chinese source, so every κ here is a sanity check, not bilingual calibration.

## How judge B was run

1. **Render.** `scripts/06d_blind_judge_kit.py render` wrote 20 batch files, each holding the first call that
   `scripts/05_run_judges.py` makes for one 5-item chunk in round 1 with prompt `v1-batch-terse` (system and user text,
   items in input order), plus `batches.json` with the ids, prompt hashes, the round-1 mapping (A = DIRECT, B = PIVOT)
   and the input SHA-256.
2. **Blinding.** The 20 batch files alone were copied to a separate directory; `batches.json`, which maps A and B to
   the systems, stayed out of it. Each of the 20 subagents was given only the path of its own batch file, with the
   instruction to make exactly one Read of that file and one Write of its raw JSON reply, and no other tool call. No
   subagent was given human labels, NIM verdicts, κ results or repository documents.
3. **Checkpoint before any comparison.** The SHA-256 of each of the 20 replies (8,904 bytes in all) was written to
   `responses_r1.sha256` (20 lines; SHA-256 of that list
   `b40f1b5d2ce5269cae013d03cc4806af0315216f9347e784741b8a5e739ac317`) at 01:54:44 TST, before `06d collect` wrote
   the run (01:55:01, `created_utc` in its run manifest) and before `06c` wrote the κ file (01:55:30). The local
   status log records it on its "01:55 blind judge r1" line. Re-checked on 14 December: all 20 replies still match
   their hashes.
4. **Audit.** A local script read the 20 subagent transcripts afterwards: 40 tool calls in all, each subagent one Read
   of its own batch file and one Write of its own reply file, and no other call (`BLIND_AUDIT OK
   agents_with_other_calls=0`).
5. **Collect.** `scripts/06d_blind_judge_kit.py collect` parsed the replies with the judge runner's own batch parser:
   100 valid rows, 0 missing, status `complete`, written in the runner's row schema as `round1_claude_blind_judge.jsonl`.
6. **Compare.** `scripts/06c_inter_judge_kappa.py` compared the two complete round-1 files with the human labels.

The checkpoint list, the audit output, the transcripts and the batch files are local and not committed.

## Data-use basis

- The 2026-12-08 decision "Gemini never sees FLORES+; no billed Gemini" (`docs/decisions.md`) keeps FLORES+ text from
  Gemini and makes the FLORES+ devtest council NIM + Claude: Claude was always a planned FLORES+ judge, Gemini never.
- That plan sends the text through the Anthropic API judge `claude_judge` (`claude-haiku-5-5`) of
  `configs/judges.yaml`, which still records `data_use_decision: null` and `access_tier: unknown` and was not run. This
  run took a different path: the FLORES+ text went to `claude-opus-5-5` through Claude Code subagents, outside
  `scripts/05_run_judges.py` and its data-use gate. `configs/judges.yaml` is unchanged.
- Raouf authorised this path on 13 December 2026 at about 23:55 TST, before the run: "if you (Claude) judge the items
  yourself, it only counts as an independent judge if it is properly blinded — isolated subagent(s) given only the item
  text and the judge prompt, with no access to human labels, prior kimi verdicts, κ results or repo docs, verdicts
  checkpointed before any comparison. Disclose the model, the blinding method and its limits (same family as the coding
  assistant, post-deadline, exploratory) wherever reported." Recorded in `docs/decisions.md` (2026-12-14 entry).

## Limits

- **Same model family.** Judge B is a Claude model, like the coding assistant (Claude Code, Opus 5.5) used to build this
  pipeline, and the subagents were started from such a session. Their independence rests on what each was given and on
  the audit above.
- **Blinding by instruction, checked afterwards.** Tool access was not technically restricted: the subagents were told
  to make one Read and one Write, and the transcripts were audited afterwards. The subagents also received the
  standing Claude Code instructions of the account that ran them (no labels, verdicts or κ in them), and the judge
  prompt reached the model as file content inside a subagent, not as the system and user messages of an API call.
- **Sampling.** The temperature of Claude Code subagents cannot be set; judge A ran at temperature 0.
- **Round 1 only.** Every pair was shown in one order (A = DIRECT, B = PIVOT), so judge B's position sensitivity is not
  measured and a position preference cannot be told apart from a system preference. Judge A changed its verdict on 14
  of 60 pairs between rounds 1 and 2 (`results/kappa_report.json`).
- **Different call histories.** Judge A re-asked failed batches in smaller chunks (32 retries in round 1), so 30 of its
  items were judged in 2-item calls or singly; judge B answered every 5-item batch once. Items in one call can
  influence each other, so the two judges did not see identical call contexts.
- **TIE rate.** Judge B gave TIE far more often (14 of 60 devtest pairs, 29 of 100 items) than judge A (2 of 60, 6 of
  100), which changes the label distribution that κ corrects for.
- **Small, single-annotator, monolingual reference.** n = 60, one annotator (Raşit Isaoglu, Turkish-only labels), so a
  sanity check, not bilingual calibration; the professor's request for Cohen's κ per direction against independent
  bilingual judgements is still not met.
- **Not the pre-registered statistic.** Judge B is not the pre-registered Claude judge (`claude-haiku-5-5` through the
  API with structured outputs), the comparison uses round-1 verdicts rather than final labels, and it was made after
  the deadline. So the A-vs-B value is not the §6 pairwise κ, and the council Fleiss' κ stays undefined.

## Third-judge attempts on the free NIM key

Before the blinded run, other free NIM models were tried as a third judge on the same 100 items (round 1,
`v1-batch-terse` unless noted, 1 worker). Each used a copy of `configs/judges.yaml` in which only the NIM model id
differed; `configs/judges.yaml` itself is unchanged. Source: each run's `run_manifest.json` and partial round-1 file
under `outputs/judgments/` (local, not committed; counts only) and the local attempt log. Times are TST.

| Run | NIM model | Calls | Outcome | Round-1 rows |
| --- | --- | --- | --- | --- |
| `run_20261213T195536Z` (22:55, 13 Dec) | `google/gemma-3-12b-it` | prompt `v1`, 1 item per call | `provider_error:NotFoundError` on the first item after 3 attempts; exit 2 | 0 |
| `run_20261213T195620Z` (22:56) | `meta/llama-3.1-8b-instruct` | 10 items per call | `provider_error:APIStatusError` on the first call after 3 attempts; exit 2 | 0 |
| `run_20261213T195733Z` (22:57) | `z-ai/glm-5.3-flash` | 10 items per call | stopped after about 2.5 min with no row (no round-1 file) | 0 |
| `run_20261213T211530Z` (00:15, 14 Dec) | `z-ai/glm-5.3-flash` | 5 items per call | stopped by the attempt script after 480 s | 20 |
| `run_20261213T212515Z` (00:25) | `thinkingmachines/inkling-2-small` | 5 items per call | stopped by the attempt script after 480 s | 5 |
| none (00:34) | `mistralai/mistral-large-4-1t-a52b` | none | refused before any call by the runner's guard: a deprecated/shut-down free endpoint (checked 2026-12-10) | 0 |
| `run_20261213T213611Z` (00:36) | `nvidia/nemotron-3.5-lightning-30b-a3b` | 5 items per call, some re-asked in 2-item calls or singly (`batch_size` of its rows) | stopped by the attempt script after 480 s | 15 |
| `run_20261213T214517Z` (00:45) | `minimaxai/minimax-m3.1-flash` | 5 items per call | stopped by the attempt script after 480 s; resumed with `05_run_judges.py --resume` at about 02:12 TST (`resumed_utc` 23:12:39Z), same config; still in progress when this file was written (round 1 at 100 of 100 rows, round 2 running); not used here | 55 at the stop |
| `run_20261213T215441Z` (00:54) | `stepfun-ai/step-5-preview` | 5 items per call | stopped by the attempt script after 480 s | 20 |

The attempt log records "no row in 480s; stopped (0 rows)" for the five runs stopped after 480 s, but that is wrong.
The attempt script looked for the new run directory once, 15 s after each launch, before the runner had created it
(each of those launch lines reads `-> run  pid`, with no run id), so it never counted any rows. The partial round-1 files hold the
counts above: rows the runner accepted, each for a distinct item, all written before the stop. These models were
answering, slowly, and the stop came from the script, not from the models. No κ is computed from any incomplete round,
and none of these runs is used in any κ. The three attempts of 13 December are also in `docs/decisions.md`
(round-1 entry) and `results/judge_run_status_2026-12-13.md`.

## Reproduce

From the repository root, with the FLORES+ source file in place (`docs/dataset.md`) and `PYTHONPATH=src`. Every file
below `outputs/judgments/` stays git-ignored: it holds FLORES+ text.

```bash
# 1. Render the round-1 batch prompts from the NIM run's input file (SHA-256 da5a6d929f3f...0ec4)
python scripts/06d_blind_judge_kit.py render --input outputs/judgments/judge_input_labelled_100.jsonl \
  --round 1 --batch-size 5 --out-dir outputs/judgments/blind_judge_r1/batches
# 2. Copy only batch_*.txt to outputs/judgments/blind_judge_r1/in (batches.json stays out). Give each batch file to
#    its own isolated subagent: one Read of that file, one Write of its raw JSON reply to
#    outputs/judgments/blind_judge_r1/responses/response_NN.txt, no other tool call.
# 3. Before any comparison, hash the replies and keep the list
sha256sum outputs/judgments/blind_judge_r1/responses/response_*.txt > responses_r1.sha256
# 4. Collect the replies into a run in the runner's schema
python scripts/06d_blind_judge_kit.py collect --batches-dir outputs/judgments/blind_judge_r1/batches \
  --responses-dir outputs/judgments/blind_judge_r1/responses --out-run-dir outputs/judgments/blind_judge_r1/run_r1 \
  --model "claude-opus-5-5 (Claude Code workflow subagents, blinded)"
# 5. Compare with the NIM run's complete round 1 and the human labels
python scripts/06c_inter_judge_kappa.py --run-a outputs/judgments/run_20261213T192551Z \
  --run-b outputs/judgments/blind_judge_r1/run_r1 --round 1 --judge-a nim_judge --judge-b claude_blind_judge
```

Step 5 writes `results/kappa_inter_judge_exploratory.json`. A new subagent run will not give the same verdicts,
because the sampling of Claude Code subagents cannot be fixed. The κ file is not in `results/handoff_manifest.json`.
