# Evaluation Outputs & Blinded Human Annotation Template

## Files

- `human_blind_template.csv` — **Blank template** (100 rows: 60 FLORES+ devtest slots `blind_devtest_001`–`blind_devtest_060` + 40 diagnostic slots `blind_diag_001`–`blind_diag_040`). It stays blank; the labels are in `human_blind_labels.jsonl`.
- `human_blind_labels.jsonl` — The 100 blind labels of Raşit Isaoglu (`Rxd3`), one record per slot in the contract schema, for `scripts/06_compute_kappa.py`. Written on 13 December 2026 by `scripts/human_blind_labels.py reconstruct` (see [Reconstruction path](#reconstruction-path-used-on-13-december-2026)). `notes` is empty in every record: the 20 free-text notes are withheld because some quote candidate text. Its lock is `results/human_blind_labels.sha256`; the text-free record of the unblinding (method, input hashes, match and orientation counts, summaries; no text, no item ids) is `results/human_blind_reconstruction.json`.

## Blinded Annotation Protocol (Raşit Isaoglu — Hop-2 & Monolingual Turkish)

Because no team member reads Chinese, Raşit Isaoglu (`Rxd3`), the team's linguistics lead and a native Turkish speaker, performs two strictly scoped evaluations on 100 blinded items (60 devtest + 40 diagnostic). He is a team member, not an independent external annotator. The annotator changed from Raouf to Raşit on 2026-12-12 (team decision).

1. **Hop-2 (`en → tr`) Adequacy Check (a separate pass after the labels lock; not run for this submission, see Resolved questions):** It needs the pivot's `intermediate_en`, which reveals which candidate is `PIVOT`, so the annotation CSV leaves it blank. Given the pivot's `intermediate_en` and the two Turkish outputs (`candidate_A`, `candidate_B` with randomized system assignment), assess whether the Turkish translation faithfully preserves the English intermediate meaning without omission, addition, or semantic distortion.
2. **Monolingual Turkish Fluency & Grammar Check:** Rate `candidate_A` and `candidate_B` independently on a 1–5 scale for Turkish grammar, agglutinative morphology (case, tense, evidential `-miş`, agreement), register consistency, and naturalness.
3. **Overall Blind Verdict:** Choose one of `A`, `B`, `TIE`, or `REVIEW` (never force a choice on ambiguous items).

## Rules

- Do **not** inspect system identities (`DIRECT` vs. `PIVOT`) until after all 100 annotations are finalized and locked.
- Back-translation is triage **only**, never a score.
- An external native Chinese–Turkish spot check of 20–30 items (including tool-drafted diagnostics and contested cases) was planned but not done before submission; diagnostic-suite results are therefore not reported.
- Labels reach `evals/human_blind_labels.jsonl` only through `scripts/human_blind_labels.py export`, or `reconstruct` when the key file is missing (see Procedure below), in the schema in `docs/contracts/judgments.md` (`id`, `annotator`, `scope`, `verdict_system`, `notes`), so `scripts/06_compute_kappa.py` computes human-vs-LLM κ.

## Procedure

The template stays blank. Mohamed (`mokamaleldin`) draws the slots and holds the unblinding key; Raşit Isaoglu (`Rxd3`) annotates a private copy and never sees the key.

| Step | Who | Machine | Inputs | Outputs | Committed by |
|---|---|---|---|---|---|
| `build-key`: `python scripts/human_blind_labels.py build-key --paired outputs/judgments/paired_test_300.jsonl` | Mohamed | His own | The council's paired file `outputs/judgments/paired_test_300.jsonl`, the template, the test ids, the diagnostics | The key `~/ch2tr_private/human_blind_key.json` (outside the repo, never committed) and `private/human_blind_annotation.csv` (gitignored) | Nothing is committed |
| Send the CSV | Mohamed | His own | `private/human_blind_annotation.csv` | Sent to Raşit over a private channel | n/a |
| Annotate | Raşit | His own | The annotation CSV | The filled CSV | n/a |
| `check`: `python scripts/human_blind_labels.py check --annotations <filled.csv> --received <as-sent.csv>` | Raşit | His own | The filled CSV and the untouched CSV he was sent | Counts only; writes nothing | n/a |
| Return the CSV | Raşit | His own | The filled CSV | Sent to Mohamed over a private channel | n/a |
| `export`: `python scripts/human_blind_labels.py export --annotations <filled.csv> --paired outputs/judgments/paired_test_300.jsonl` | Mohamed | His own | The filled CSV, the key, the same paired file | `evals/human_blind_labels.jsonl` and `results/human_blind_labels.sha256` | Mohamed |

The annotation CSV is UTF-8 with a BOM and uses `;` as the delimiter, so Turkish-locale Excel reads the delimiter and the Turkish characters correctly. Before opening the CSV, Raşit copies it and keeps both copies: the untouched copy is what `check --received` needs. He opens the working copy in Excel with Data > From Text/CSV, every column set to Text, rather than by double-clicking, because Excel can turn a candidate starting with `=`, `+`, `-` or `@` into a formula. `build-key` prints how many slots have such a candidate; Mohamed sees that count in its output.

All 100 `overall_blind_verdict` cells must be filled (`A`, `B`, `TIE` or `REVIEW`; use `REVIEW` when undecidable). In the annotator's copy `item_id`, `diagnostic_category` and `intermediate_en` stay blank: the item id and category would help look an item up, and the pivot's own intermediate English next to the candidates would reveal which one is `PIVOT`.

`export` with the key is the normal route. The labels of this submission took the reconstruction path below, because the key file could not be found.

### Reconstruction path (used on 13 December 2026)

The key file that `build-key` wrote on the borrowed RTX 5070 Ti laptop (since returned) could not be found on the integration laptop, its worktrees or the team Drive. On Raouf's instruction, after labelling had closed, the slot → item and A/B mapping was rebuilt deterministically by exact text match with `python scripts/human_blind_labels.py reconstruct` (`--help` lists its options). It reads the completed CSV, the CSV as sent, the NLLB `test_300` beam-4 direct and pivot prediction files with their run manifests, and the council's paired file:

- Each row's stripped `candidate_A_tr`/`candidate_B_tr` pair is matched, in both orientations, against the stripped hypothesis pairs of the two prediction files, only within the row's split (`flores_devtest_*` for devtest rows, `diag_*` for diagnostic rows).
- The prediction files must be the ones whose SHA-256 equals the `predictions_sha256` committed in `outputs/translations/nllb_direct/test_300/beam4/run-manifest.json` and `outputs/translations/nllb_pivot/test_300/beam4/run-manifest.json`. The prediction text stays uncommitted (FLORES+ terms).
- A row whose two candidates are identical has no knowable orientation. The tool refuses it unless `--accept-identical-ties` is given, and then accepts it only with a `TIE` or `REVIEW` verdict and equal fluency scores; its orientation is recorded as undetermined, never guessed.
- It writes `evals/human_blind_labels.jsonl`, the lock `results/human_blind_labels.sha256` and the text-free record `results/human_blind_reconstruction.json`, and withholds the free-text notes.

| Check on 13 December 2026 | Result |
|---|---|
| Completed CSV used (the team's copy) | SHA-256 `f9af178ea6db0c09a4fbfa5cdf219b4e93ad2ef85c462aa7056ce8055e723896` |
| `check` on it | 100 slots: A 34, B 37, TIE 29, REVIEW 0 |
| Never-edited columns against the CSV as sent (SHA-256 `411b2f11226070bac01437993f509c50364b0607c7f9fd8f77981fa9c3851d78`) | 700 of 700 cells equal |
| `hop2_en_to_tr_verdict` against `overall_blind_verdict` | Equal in 100 of 100 rows |
| Prediction files against their committed manifest hashes | Direct `d04fba06…aabcada`, pivot `7f671323…479b87`: both equal |
| Paired file `paired_test_300.jsonl` (SHA-256 `1655a002…8d60`) against those predictions | Equal on 300 of 300 items |
| Matches | 99 rows unique, 1 identical-candidate row, 0 ambiguous, 0 unmatched |
| Orientation, devtest (60) | 30 A = DIRECT, 30 A = PIVOT (the balanced design) |
| Orientation, diagnostics (40) | 20 A = DIRECT, 19 A = PIVOT, 1 undetermined (byte-identical candidates; labelled `TIE` with equal fluency, so `TIE` whatever the orientation; Raouf approved this treatment) |

Raouf, the integration lead, ran the reconstruction tool-assisted (Claude). Mohamed remains the key holder of record and never annotated; Raşit saw neither the key nor the mapping.

## Blinding window

Until the labels lock is on `main`:

- Raşit, the annotator, holds no predictions, intermediate English, paired files or judge outputs.
- Raşit does not review or merge pull requests that quote per-item system outputs.
- Raouf runs the `docs/open-items.md` item 5 dry run only after the lock.
- The CSV moves only over a private channel, never through a Sheets or Drive conversion or a public link.
- `notes` must not quote devtest candidate text.

## Resolved questions (13 December 2026)

1. **Hop-2 check.** It needs the pivot's intermediate English, which unblinds `PIVOT`. The separate pass was not run for this submission. The annotator's `hop2_en_to_tr_verdict` equals `overall_blind_verdict` in all 100 rows and he never saw `intermediate_en`, so the exported verdicts are monolingual Turkish judgements.
2. **Export of fluency, `target_lang_ok` and hop-2 values.** The labels file keeps the contract fields only; per-item fluency, `target_lang_ok` and hop-2 values are not exported. The fluency means per group (positional and, after unblinding, per system) are in `results/human_blind_reconstruction.json`.
3. **Scope string.** Kept: the labels carry the contract value `hop2_en_to_tr_and_monolingual_tr`, and the dated note is `docs/decisions.md` (2026-12-13), which records that the verdicts are monolingual Turkish only.
