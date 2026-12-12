# Evaluation Outputs & Blinded Human Annotation Template

## Files

- `human_blind_template.csv` — **Blank template** (100 rows: 60 FLORES+ devtest slots `blind_devtest_001`–`blind_devtest_060` + 40 diagnostic slots `blind_diag_001`–`blind_diag_040`). No labels are filled in yet.
- `human_blind_labels.jsonl` — Created after Raşit Isaoglu (`Rxd3`) completes the blinded annotations, by `scripts/human_blind_labels.py export` (see the procedure below), for `scripts/06_compute_kappa.py`. Its lock is `results/human_blind_labels.sha256`.

## Blinded Annotation Protocol (Raşit Isaoglu — Hop-2 & Monolingual Turkish)

Because no team member reads Chinese, Raşit Isaoglu (`Rxd3`), the team's linguistics lead and a native Turkish speaker, performs two strictly scoped evaluations on 100 blinded items (60 devtest + 40 diagnostic). He is a team member, not an independent external annotator. The annotator changed from Raouf to Raşit on 2026-12-12 (team decision).

1. **Hop-2 (`en → tr`) Adequacy Check (a separate pass after the labels lock; see Open questions):** It needs the pivot's `intermediate_en`, which reveals which candidate is `PIVOT`, so the annotation CSV leaves it blank. Given the pivot's `intermediate_en` and the two Turkish outputs (`candidate_A`, `candidate_B` with randomized system assignment), assess whether the Turkish translation faithfully preserves the English intermediate meaning without omission, addition, or semantic distortion.
2. **Monolingual Turkish Fluency & Grammar Check:** Rate `candidate_A` and `candidate_B` independently on a 1–5 scale for Turkish grammar, agglutinative morphology (case, tense, evidential `-miş`, agreement), register consistency, and naturalness.
3. **Overall Blind Verdict:** Choose one of `A`, `B`, `TIE`, or `REVIEW` (never force a choice on ambiguous items).

## Rules

- Do **not** inspect system identities (`DIRECT` vs. `PIVOT`) until after all 100 annotations are finalized and locked.
- Back-translation is triage **only**, never a score.
- An external native Chinese–Turkish spot check of 20–30 items (including agent-drafted diagnostics and contested cases) was planned but not done before submission; diagnostic-suite results are therefore not reported.
- Labels reach `evals/human_blind_labels.jsonl` only through `scripts/human_blind_labels.py export` (see Procedure below), in the schema in `docs/contracts/judgments.md` (`id`, `annotator`, `scope`, `verdict_system`, `notes`), so `scripts/06_compute_kappa.py` computes human-vs-LLM κ.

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

## Blinding window

Until the labels lock is on `main`:

- Raşit, the annotator, holds no predictions, intermediate English, paired files or judge outputs.
- Raşit does not review or merge pull requests that quote per-item system outputs.
- Raouf runs the `BLOCKED.md` item 5 dry run only after the lock.
- The CSV moves only over a private channel, never through a Sheets or Drive conversion or a public link.
- `notes` must not quote devtest candidate text.

## Open questions

1. **Hop-2 check.** It needs the pivot's intermediate English, which unblinds `PIVOT`. Proposal: a separate pass after the labels lock. Not built yet.
2. **Export of fluency, `target_lang_ok` and hop-2 values.** Their value sets are undefined and kappa does not use them, so they are not exported yet.
3. **Scope string.** Export writes the contract value `hop2_en_to_tr_and_monolingual_tr`, and kappa's `HUMAN_CONSTRUCT_NOTE` (`src/ch2tr/judging/kappa.py`) says hop-2 adequacy + Turkish fluency. With hop-2 deferred, the v1 verdicts are monolingual Turkish only. The team decides whether to rename the scope (contract and kappa note) or keep it with a dated note.
