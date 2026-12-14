# Judge Engineering — LLM-as-a-Judge Council (CH2TR)

Owner: Mohamed Kamaleldin Eliwa (`mokamaleldin`), Judge Engineer. Builds on Raouf's judge runner (PR #6,
`feat/judge-runner`, merged 2026-12-12). This page is the single reference for how the judges work, what protects the data, how the
statistics are computed, and what is still blocked. Record formats are in `docs/contracts/judgments.md`.

> **Status (2026-12-14).** All judge infrastructure is implemented and tested offline. Mock numbers come from
> mock judges on synthetic input and are labelled `MOCK / SYNTHETIC - NOT EXPERIMENTAL RESULTS`.
>
> A live run of the NVIDIA NIM judge `moonshotai/kimi-k3.1-pro` (temperature 0, single judge; Claude and Gemini were
> not run) with prompt `v1-batch-terse` (5 items per call, verdict and target-language flags only; Raouf approved
> this emergency batching because the free-tier key answered about one call at a time) finished all three rounds on
> the 100 human-labelled items at 00:13:44 TST on 14 December, after one resume. The round-1 κ of PR #26 came first; this three-round
> result replaces it. The council Fleiss' κ of `experiments/PROTOCOL.md` §6 cannot be computed with one judge
> (`council_fleiss_kappa` is `null` in `results/kappa_report.json`). Secondary statistics from the same §6 list,
> FLORES+ devtest, n = 60 (`results/kappa_report.json`): human-vs-LLM κ (human label vs the judge's final label from
> rounds 1 and 2) 0.2749 (95% CI 0.1033 to 0.4465, McHugh band warning (<0.60, McHugh 2012 rule of thumb)); swap κ
> 0.3633 with 23.33% position flips; round 3 vs human 0.328. Per-round history, with round 1 at 0.3668, is in
> `results/kappa_rounds_partial.json`; rounds 1 and 3 showed every pair as A = DIRECT, B = PIVOT (round 2 swaps), so
> one round's κ cannot separate preference from position. At tag `submission-2026-12-14` the committed
> `configs/judges.yaml` (SHA-256 `27e4f36d…`) differs from the file the run recorded (`22b734fe…`, the file at commit
> `2b2745c`) in comment lines only (`git diff 2b2745c submission-2026-12-14 -- configs/judges.yaml`). *(After the
> deadline, PR #41 changed the `jev_judge` block, so on `main` the file is `98a503cd…` and also differs there; the
> `nim_judge` settings are unchanged.)* So resuming that run with the committed file fails the config
> fingerprint check. The human labels are blind monolingual Turkish judgements from one annotator,
> while the judge reads the Chinese source, so these κ compare different constructs and are a sanity check, not
> bilingual calibration; the professor's request for Cohen's κ per direction against independent bilingual
> judgements (`presentation/README.md`) is therefore not met in this submission. No system comparison rests on the
> judge. See [decisions.md](decisions.md) (2026-12-14 entry).
>
> Exploratory (chosen post hoc), round 1 only: a blinded Claude judge (`claude-opus-5-5` as 20 isolated Claude Code
> subagents, the same model family as the coding assistant used to build this pipeline; not the configured
> `claude_judge`) judged the same 100 items with the same `v1-batch-terse` round-1 prompt text. On the FLORES+ devtest
> pairs (n = 60, one Turkish-only annotator; `results/kappa_inter_judge_exploratory.json`): human vs blinded Claude
> κ 0.425 (95% CI 0.2405 to 0.6095), human vs NIM round 1 0.3668, NIM vs Claude 0.3896, all in the warning band. It
> changes no council κ, which stays undefined, and no system comparison. Method, blinding, its limits and the other
> judges tried: `results/third_judge_exploratory.md`.
> The blinded Claude run used round 1 only (`scripts/06d_blind_judge_kit.py --round 1`, its default; A = DIRECT,
> B = PIVOT in every item), so both judges saw the same order and a position bias they share cannot be told apart
> from agreement. The FLORES+ text went to Claude Code subagents on Raouf's recorded decision of 2026-12-13
> (`docs/decisions.md`, 2026-12-14 entry on its data-use basis); `claude_judge` in `configs/judges.yaml` still records
> no data-use decision.

## 1. Why judges, and why this design

- **BLEU alone is not enough.** BLEU and chrF++ count n-gram overlap with one human reference. A translation that
  reverses who did what to whom, drops a negation or swaps a number can keep most n-grams; a correct paraphrase can
  lose them. For Chinese → Turkish (isolating → agglutinative) the reference is also only one of many correct
  morphological realisations. Judges read the *source* and decide which translation keeps the meaning.
- **Blind judging.** The judge never learns which candidate is the direct and which the English-pivot route, which
  model produced it, the intermediate English, the reference (until Round 3), other judges' votes or human labels.
  Otherwise the judge could reward a route rather than a translation.
- **A/B swap.** LLM judges prefer a position (often the first). Round 2 asks the same question in a fresh call with
  A and B swapped. Labels are mapped back to systems (DIRECT/PIVOT) before comparison, so "A then B" can be the
  *same* preference. Disagreement after remapping is position bias or instability; swap-remapped Cohen's κ measures it.
- **Reference-aware Round 3.** FLORES+ references are translations of English originals and can omit or alter
  information. Round 3 shows the reference, asks the judge to audit it against the source first, and records
  conflicts. Its decision is kept *beside* the reference-free decision, never written over it.
- **A council, not one judge.** Different model families make different mistakes. Two judges (NIM + Claude) on
  FLORES+ must agree; three (with Gemini) on team diagnostics need a 2-of-3 majority. Any split goes to `REVIEW` for a
  bilingual human instead of picking a favourite provider.

## 2. Architecture

| Layer | Module | Responsibility |
|---|---|---|
| Input validation | `council.validate_judge_items` | required fields per direction, non-empty strings, unique ids, reserved marker refused |
| Provenance & authorization | `provenance.py` | trusted team-diagnostic inventory (bound to id), FLORES+ hash denylist, candidate inventory, provider access tiers |
| Prompt construction | `prompts.py` | v1 frozen text; v2 direction-specific rubrics with nonce data boundaries |
| Provider adapters | `council.Live*Judge`, `jev.py` | NIM (OpenAI-compatible, T=0), Claude (structured outputs), Gemini (schema JSON, diagnostics only), Jev (TypeSafe System One typed answers; opt-in, gated, capped spend) |
| Reply validation | `parsing.py` | strict JSON, duplicate keys, refusals, truncation, safe failure codes |
| Retry & failure | `council._judge_with_retries` | bounded re-send of the same prompt; failure = safe code, never a verdict |
| Orchestration | `council.run_judge_rounds` | stateless Rounds 1–3, row-level checkpoints, resume, run manifest |
| Council aggregation | `council.build_council_rows` | per-round majority, R1↔R2 flip rule, review reasons |
| Human calibration | `calibration.py` | label schema, ids, count, coverage, SHA-256 lock, construct statement |
| Statistics | `kappa.py` | Cohen, Fleiss, CIs, rates, confusion matrices, strata |
| Safe export & figures | `export.py`, `figures.py` | allowlisted export, ID-only review queue, labelled figures |
| Synthetic input | `synthetic.py` | offline end-to-end benchmark input (never experimental data) |

## 3. The three rounds

| Round | Sees | Candidate order | Mapping back |
|---|---|---|---|
| 1 — blind, reference-free | source, A, B | A = direct, B = pivot | A→DIRECT, B→PIVOT |
| 2 — position swap | source, A, B (fresh call) | A = pivot, B = direct | A→PIVOT, B→DIRECT |
| 3 — reference-aware | source, reference, A, B | A = direct, B = pivot | A→DIRECT, B→PIVOT |

Every call is stateless: one prompt, no history, no earlier reply (tested). With the batched prompt versions below, one call holds several items (`--batch-size`, at most 20), still with no history and no earlier reply. Verdicts: `A`, `B`, `TIE`, `REVIEW`.
Judgment rows store the prompt's SHA-256, never the prompt.

### Prompt versions

- **v1** — the frozen PROTOCOL v1.1 text (`prompts.ROUND1_BLIND_PROMPT`, `ROUND3_REFERENCE_AWARE_PROMPT`), zh→tr only.
  Unchanged byte for byte.
- **v2** — proposed PROTOCOL v1.2 amendment (Mohamed, 2026-12-10). Mock runs may use it; **live runs on v2 need
  `prompt_v2_approval: "<approved>, Raouf, <YYYY-MM-DD>"` in `configs/judges.yaml`** (or set `prompt_version: v1`).
  What v2 adds:
  - *zh→tr rubric:* 把/被 role assignment, negation scope, numbers/dates, names and their Turkish transliteration;
    dropped subjects/objects; aspect markers and Turkish tense-aspect; classifiers and measure words; segmentation
    errors; idioms; gendered Chinese pronouns versus gender-neutral Turkish *o*; Turkish case marking, suffix order,
    vowel and consonant harmony, SOV order, evidentiality (-DI vs -mIş), register; wrong-language output and English
    calques (meaning lost through a pivot).
  - *tr→zh rubric* (not a reuse of the Turkish-target one): case roles carried into Chinese order or 把/被; forced
    他/她 choice from Turkish *o*; -mIş evidentiality expressed lexically or lost; measure words; aspect; Simplified
    script; Chinese word choice and segmentation.
  - *Semantic priority:* meaning outranks style; lexical difference from the reference is not an error; length is
    not rewarded; in Round 3 the source wins where the reference conflicts with it.
  - *Untrusted-data boundaries:* every text sits between `<<<CH2TR_<nonce> LABEL>>>` markers. The nonce is a hash of
    the item's own texts: deterministic (reproducible prompt hashes) and impossible for the text's author to embed.
    Input holding the marker prefix is refused. The prompt says the texts are data, never instructions.
  - *Closed code lists:* `error_codes_A/B` (25 linguistic codes) and Round 3 `conflict_types`
    (`reference_omission`, `reference_addition`, `reference_entity_error`, `reference_meaning_change`,
    `reference_ambiguity`, `source_ambiguity`); `source_ref_conflict` must be true exactly when a type is listed.
  - *No quoting:* the rationale must not copy any input text. Rationales that do anyway are redacted in the local rows
    (`rationale_redacted: true`) and are never exported.
- **v1-batch** — the v1 text with several items in one call (`--batch-size` up to 20 in `scripts/05_run_judges.py`, above 1 only with a batch version; the v1
  instructions appear once, then each item). One JSON object keyed by item id comes back. Added for the free-tier rate
  limit; each item still gets its own verdict, but the items of one call share one prompt and one reply.
- **v1-batch-terse** — v1-batch where each item's reply holds only the non-text fields the council reads (the verdict,
  plus the target-language flags in rounds 1 and 2 and the source/reference conflict flag in round 3), with no
  rationale. This is the version of the reported NIM run (5 items per call; `results/kappa_rounds_partial.json`,
  `run.prompt_version`). It was an emergency deviation from the frozen protocol, see `docs/decisions.md` (2026-12-13
  round-1 κ entry) and `results/final/report.md` ("Deviations from the frozen protocol").

The accepted values of `--prompt-version` are `v1`, `v2`, `v1-batch` and `v1-batch-terse` (`RUN_PROMPT_VERSIONS` in
`src/ch2tr/schemas/validators.py`).

## 4. Council decision rules (PROTOCOL v1.1 §6, unchanged)

Per round, on system labels:
- **FLORES+ devtest (NIM + Claude):** both agree → that label; a 1–1 split → `REVIEW`. No provider is preferred.
- **Team diagnostics (NIM + Claude + Gemini):** a label with ≥ 2 votes wins; a three-way split or ≥ 2 `REVIEW` votes
  → `REVIEW`.
- **Final (reference-free)** = Round 1 council if it equals Round 2 council, else `REVIEW`.
- **Round 3 council** is reported as `r3_council` next to `final`; it never replaces it.

Each council row lists `review_reasons` (codes): `round<n>_split`, `round<n>_review_votes`, `direct_pivot_reversal`,
`tie_preference_disagreement`, `position_flip_to_review`, `source_ref_conflict`, `reference_aware_disagrees`,
`missing_votes`; and `position_inconsistent_judges` (judges whose own Round 1 and Round 2 labels differ).
`needs_human_review` = final is `REVIEW`, or a source–reference conflict, or Round 3 disagrees with the final.

**Technical failures are not verdicts.** A reply that never validates after `council.max_attempts` (3) stops the run
with a safe failure code (`invalid_json`, `duplicate_key`, `truncated`, `refusal`, `schema_invalid`,
`unexpected_key`, `non_finite_number`, `empty_reply`, `not_an_object`, `provider_error:<Class>`). No `REVIEW` is
invented, no row is dropped, no replacement verdict is made. Missing or duplicate votes in a council are a hard error.

## 5. Dataset protection (fail closed)

| Threat | Control |
|---|---|
| FLORES+ to Gemini (any tier) | `LiveGeminiJudge.flores_allowed = False` (class constant); `items_for_judge` routes it trusted diagnostics only |
| Diagnostic id carrying foreign text | an item is a team diagnostic only if id, source and reference equal the committed record *for that id* |
| FLORES+ disguised as a candidate | any field whose SHA-256 is in `data/splits/{dev,devtest}*.ids.jsonl` makes the item restricted |
| Candidate not produced by our MT runs | live Gemini requires `--candidate-manifests`; hypotheses must come from completed, non-mock runs over committed diagnostics whose predictions still match their recorded SHA-256 |
| Restricted text to free/unknown tiers | NIM and Claude need `access_tier` ∈ {paid, trial_terms_reviewed, institutional} **and** a dated `data_use_decision` |
| Paid calls without approval | Claude needs `access_arrangement`; Jev needs a full recorded contract and a hard budget |
| Prompt injection in sources/candidates | nonce-bounded data blocks, explicit data-not-instructions rule, reserved marker refused |
| Key leakage | keys read from env only; printed failures are codes only; `redact_secrets` for any shown text; tested with a client whose error embeds the key |
| Sensitive text in errors | parse errors never quote the reply; client exception messages are never printed or stored |
| Restricted text in rationales | v2 forbids quoting; quoting rationales are redacted locally; rationales never exported |
| Raw artifacts in Git | `outputs/judgments/` gitignored; publication only through 06's allowlisted export |
| Mock results published | 06 refuses to write a mock run under `results/` or `figures/`; mock artifacts carry the banner |

The FLORES+ hash denylist only catches exact copies, and the candidate inventory needs Omar's local prediction files;
both are layers, not proofs. The outside-the-code rule (no Gemini-backed coding assistant on FLORES+ files,
CONTRIBUTING §5) still applies.

## 6. Reproducibility

Each run directory `outputs/judgments/run_<UTC>/` holds `run_manifest.json` (atomic writes): run id, UTC times,
duration, status (`in_progress` / `incomplete` / `complete`), mode (`mock` / `live`), direction, git commit (with
`-dirty`), protocol and prompt version, per-round prompt-template SHA-256, items SHA-256, config and input-file
SHA-256, judges (provider, exact model id, settings, role), rounds, max attempts, expected/completed/retry counts per
judge-round, withheld items, human-label lock hash (live full runs), output-file SHA-256s, and the failure code of a
stopped run. Rows are checkpointed one by one (`partial_round<n>_<judge>.jsonl`, fsync'd) and published by atomic
rename only after every round succeeded. `--resume <run dir>` continues a stopped run only when input, config,
prompts, judges and mode are identical; checkpointed rows are re-checked against their prompt hashes.
A run never reuses a directory, and 06 refuses runs whose outputs changed after the manifest was written.

## 7. Statistical methods (`kappa.py`)

- Labels are system labels after remapping; 4×4 tables over DIRECT, PIVOT, TIE, REVIEW (REVIEW and TIE are kept, not
  excluded).
- **Swap-remapped Cohen's κ** per judge (Round 1 vs Round 2) and pooled over council judges; **pairwise Cohen's κ**
  per judge pair for each round; **Fleiss' κ** per round over the council; **human vs council** κ for the
  reference-free final and, separately, the Round 3 decision.
- κ = (p_o − p_e)/(1 − p_e). When p_e = 1 (one label throughout) κ is **undefined** and reported as `null` with a
  status, never 1.0 or 0.0. Tests check equality with `sklearn` and `statsmodels`.
- **CIs (95%):** asymptotic SE for Cohen's κ; seeded percentile bootstrap over items (1,000 resamples, seed
  20261214) for Fleiss' κ; Wilson score for every proportion.
- **Rates:** per vote (judge × item) and per item (council rows), always named: position flips, share of "A" votes
  (position bias; 50% = none), TIE/REVIEW shares, council REVIEW rate, needs-human-review rate, Round 3 conflict rate
  (per vote and per item), Round 3 preference change (per item, and per judge versus its Round 1 vote).
- **Strata never pooled:** headline = FLORES+ devtest items; diagnostics separately (after the outside native check);
  one report per direction (`results/kappa_report.json` for zh→tr, `results/kappa_report_tr-zh.json` for tr→zh);
  supplementary judges (Jev) beside the council, never in it.
- **Validation:** duplicate ids, a mapping that is not the round's, a stored label that contradicts the verdict,
  judges with different item sets, or rows that do not match the manifest's expected counts all exit 2.
- McHugh (2012) bands are quoted as rules of thumb only.

## 8. Human calibration (`calibration.py`)

Before any full live run, `05_run_judges.py` requires the labels file and its lock to pass `label_problems`: exactly
the contract fields and types, valid labels, unique ids, a count between the **minimum (50)** and the **target (100)**,
and a matching SHA-256 lock. The minimum is the team rule (Raouf: `MIN_HUMAN_LABELS = 50` in PR #6 and
`BLOCKED.md` item 6); the target is the 60 devtest + 40 diagnostic blind slots of PR #8
(`calibration.min_human_labels` / `target_human_labels`). PR #8's export always writes one row per slot, with `REVIEW`
where Raşit could not decide, so reports also state **decided** (DIRECT/PIVOT/TIE) versus **REVIEW** labels, coverage
of the target per stratum, and the limitation when fewer than 100 labels, or fewer than 50 decided ones, exist
(`calibration_summary`; the run manifest stores the counts, the kappa report shows them under
`human_calibration.counts`). The lock hash is written into the run manifest. `06_compute_kappa.py` compares
humans with judges on a live run only if the labels file still has that hash, so the labels provably existed before
the judges ran and did not change after. This code never creates or edits labels.

**Construct caveat.** The labels were planned as hop-2 EN→TR adequacy plus monolingual Turkish fluency. The labels
exported on 2026-12-13 (`evals/README.md`) are monolingual Turkish judgements only: the annotator never saw the
intermediate English, and the separate hop-2 pass was not run. That is a
different construct from bilingual zh→tr adequacy. Reports say so (`construct.claim`) unless a professor approval is
recorded (`calibration.professor_approval` / `--professor-approval`). Human calibration is reported per direction.

## 8a. Judge input and readiness

- **Judge input (`scripts/build_judge_pairs.py`, `ch2tr.judging.pairs`).** Omar's handoff names
  `outputs/judgments/paired_test_300.jsonl` as the judge input (direct and pivot predictions joined on `id` with source
  and reference). The SHA-256 recorded in `results/human_blind_reconstruction.json` (`paired_sha256`, 300 items) is
  that of the team Drive copy, which holds the candidates only, with no source or reference; on 2026-12-13 it is in
  place on the integration laptop and hash-checked. `scripts/run_nim_judge_and_kappa.py` therefore joins it by `id` with
  the FLORES+ source file `data/raw/test_300.jsonl` (`--sources`, checked row by row against
  `data/splits/test_300.ids.jsonl`) into the git-ignored `outputs/judgments/judge_input_test_300.jsonl`, which 05
  reads. The builder does the join from the run manifests and refuses: a system other than the pair Raouf
  records in `configs/judges.yaml` `judge_pair` (the frozen protocol lists five systems but does not name the judged
  pair, so none is chosen in code); mock, unfinished, wrong-direction or wrong-pipeline runs; a `num_beams` other than
  the recorded one (protocol §4: beam 4) or different on the two sides; predictions whose SHA-256 differs from the run
  manifest; missing, extra or duplicate ids; and, for zh→tr, any source or reference that does not hash to the
  committed `data/splits/test_300.ids.jsonl` values (this proves the FLORES+ file is the frozen team handoff without
  anyone reading it). The output is written atomically, only to a git-ignored path, with a text-free sidecar
  `paired_test_300.pairs.json` (systems, revisions, decoding, file hashes, strata, identical-candidate count).
- **Sample sizes.** Judge sample (forward): 300 items = 250 frozen devtest items + 50 team diagnostics; reverse: 10
  team diagnostics. The full translation benchmark (FLORES+ devtest, 1,012 items) and NTREX-128 (1,997 items, `results/ntrex128/`)
  are separate automatic-metric experiments; judge results never describe them.
- **Readiness (`scripts/check_judge_readiness.py`, `ch2tr.judging.readiness`).** One line per prerequisite with READY /
  BLOCKED / MISSING / INVALID and an owner: dependencies, config, prompt approval, committed splits and diagnostics,
  leakage certificate, recorded judge pair, the paired input (by sidecar and hash only), the Gemini candidate
  inventory, the human-label gate, each provider's recorded decisions, API-key *presence* (never validated or printed,
  so present does not mean working), Jev, and output-folder safety (git-ignored, no mock output under `results/` or
  `figures/`, no unfinished live run). It makes no network or judge call. Exit 0 only when every required check is
  READY. The live procedure is `docs/JUDGE_RUNBOOK.md`.

## 9. Commands (offline; no keys)

```bash
# tests and submission check
python -m pytest
python scripts/verify_submission.py

# frozen Phase 4 exit criterion (10 items, 1 mock judge)
python scripts/05_run_judges.py --dry-run --mock --input <paired.jsonl>

# full offline mock benchmark (SYNTHETIC): input -> three rounds -> council -> kappa -> safe report -> figures
python -m ch2tr.judging.synthetic --direction zh-tr --out outputs/judgments/synthetic_zh-tr.jsonl
python scripts/05_run_judges.py --mock --input outputs/judgments/synthetic_zh-tr.jsonl
python scripts/06_compute_kappa.py --judgments-dir outputs/judgments/run_<UTC>   # writes *.MOCK.* in the run dir
# reverse direction
python -m ch2tr.judging.synthetic --direction tr-zh --out outputs/judgments/synthetic_tr-zh.jsonl
python scripts/05_run_judges.py --mock --direction tr-zh --input outputs/judgments/synthetic_tr-zh.jsonl
```

Live (Raouf only, after `BLOCKED.md` item 6 and `docs/open-items.md` items 2, 3, 5, 11, 13 and, for Gemini, 14).
The NIM-only run is one command, `python scripts/run_nim_judge_and_kappa.py` (`docs/open-items.md`). The `--input`
below must carry the source text: a file rebuilt by `scripts/build_judge_pairs.py`, or the joined
`outputs/judgments/judge_input_test_300.jsonl` that the runner writes; the locked candidates-only pairs file alone
stops at 05's input check (§8a).

```bash
python scripts/05_run_judges.py --dry-run --input outputs/judgments/paired_test_300.jsonl     # NIM only, 10 items
python scripts/05_run_judges.py --input outputs/judgments/paired_test_300.jsonl \
    --candidate-manifests "outputs/translations/*/diagnostics_primary_50/beam4/run-manifest.json"
python scripts/06_compute_kappa.py --judgments-dir outputs/judgments/run_<UTC> --expected-ids data/splits/test_300.ids.jsonl   # 300-item run; for the 100 labelled items use outputs/judgments/labelled_100.ids.jsonl
python scripts/05_run_judges.py --resume outputs/judgments/run_<UTC> ...   # after a provider outage
```

## 10. Verified results so far

| Check | Result (2026-12-10, macOS, Python 3.12.12) |
|---|---|
| Baseline before this work (PR #6 head) | 207 passed, 1 skipped (with judge SDKs installed); 202 passed, 6 skipped (lean dev env) |
| `python -m pytest` after this work | 318 passed, 1 skipped (the skip is `nltk`, a metrics test) |
| `python -m pytest` after the integration pass (2026-12-10 evening) | 341 passed, 1 skipped; with PR #8 merged in a scratch branch, 536 passed, 1 skipped |
| Offline rehearsal at the real size (300 synthetic items: builder → PR #8 export with a throwaway key → gate → 05 → 06) | exit 0; 1,950 judge rows, 300 council rows, 0 duplicates, 0 swap-mapping errors, Gemini on 50 diagnostics and 0 FLORES+ ids, 0 text leaks in report / safe export / review queue, 14 figures (MOCK); partial run and mock-to-`results/` refused |
| `python scripts/verify_submission.py` | exit 0 (`scaffold verified`) |
| `ruff check --select E,F,W --ignore E501` on judging code and judge tests | all checks passed |
| Offline mock end-to-end, zh→tr and tr→zh (40 synthetic + 10 diagnostics each) | exit 0; 330 judge rows each; council, kappa report, review queue, safe export and 12 figures, all marked MOCK |

The mock numbers (for example a mock swap κ near 0.9) describe the hash-based mock judge, not any translation system.
They are not results and are not reported anywhere outside the gitignored run directories.

## 11. Known limitations

- Only the NIM judge has made live calls (2026-12-13 to 14; all three rounds on the 100 human-labelled items, see `results/judge_run_status_2026-12-13.md`); the Claude and Gemini request shapes are
  verified against the installed SDKs only (anthropic 2.20.0, google-genai 3.8.0).
  The blinded round-1 Claude judge of `results/third_judge_exploratory.md` ran through Claude Code subagents
  (`scripts/06d_blind_judge_kit.py`), not through the runner's Claude client.
- v2 prompts need Raouf's approval; the frozen v1 prompts (zh→tr only) are the only live option without it. The reported live run used the batched `v1-batch-terse` (5 items per call), approved as an emergency deviation (`docs/decisions.md`: the 2026-12-13 night entry for `v1-batch`, the 2026-12-13 round-1 κ entry for `v1-batch-terse`).
- The refusal detector uses English patterns; a refusal phrased otherwise would pass if it is schema-valid.
- The rationale-quote check is a substring heuristic (6 CJK / 24 Latin characters).
- The FLORES+ denylist matches exact NFC text only; near-copies are not detected.
- Fleiss' κ needs every council judge to rate every item of a stratum (guaranteed by the runner).
- Jev answers typed questions only: it writes no error lists, and its rationale is its choice probabilities (`docs/contracts/judgments.md`). It ran once, after the deadline, as an exploratory single judge (`results/exploratory_judges/jev/`).
- Human calibration is not bilingual (Section 8): the locked labels are monolingual Turkish judgements.
- Diagnostics are mostly tool-drafted and unchecked; their stratum is reported only after the native check.

## 12. Mohamed's contribution versus earlier work

Already in PR #6 (Raouf, `afel6`): the stateless three-round runner, A/B swap and remapping, the 2-of-3 / 1–1
council rule, bounded retries with partial files, the Gemini FLORES+ guard by `(source, reference)` pair, Claude and
Gemini structured outputs, the human-label lock floor, and the first kappa report.

Added by Mohamed in PR #10 (`feat/mohamed-judge-engineering`, merged 2026-12-13): the parsing module (duplicate keys, truncation, refusal, fence
policy, safe codes, key redaction), the provenance and authorization module (id-bound inventory, FLORES+ hash
denylist, candidate inventory, access tiers, Claude arrangement), v2 prompts for both directions with injection-safe
boundaries and closed code lists, run manifests with checkpoint/resume, council review reasons and the
reference-aware-change flag, direction support (tr→zh), the rewritten statistics (undefined κ, CIs, per-vote/per-item
rates, Round 3 metrics, validation, supplementary judges), the calibration gate, the safe export and review queue,
figures, the Jev guard, the synthetic benchmark, 111 new tests, and this documentation.
