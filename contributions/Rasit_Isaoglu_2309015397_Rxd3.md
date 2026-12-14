# Contribution Record: Raşit Isaoglu

- **Role:** Linguistics & Presentation Lead
- **Student ID:** 2309015397
- **GitHub Login:** `Rxd3`

## Owned Paths

- `data/diagnostics/`
- `analysis/mqm_error_table.md`, `analysis/six_contrast_cases.md`
- `docs/error_analysis.md`
- `presentation/`
- `evals/human_blind_labels.jsonl` (blind annotator since 2026-12-12)

## Deliverables & Status

| Deliverable | Status | Evidence / PR |
|---|---|---|
| Hop-2 (en→tr) & monolingual Turkish blind labels (100 items: 60 devtest + 40 diagnostic) as the blind annotator: the team's linguistics lead and a native Turkish speaker; a team member, not an independent external annotator | Done (13 Dec 2026): blind annotation of all 100 pairs complete (annotator since 2026-12-12, team decision); he never saw the key or the A/B mapping; the 60 FLORES+ devtest pairs are the headline. The verdicts are monolingual Turkish: the separate hop-2 pass against the intermediate English was not run | Protocol in `evals/README.md`; his completed sheet was exported and committed by Raouf (PR #13, `6cf9f43`) as `evals/human_blind_labels.jsonl`, hash-locked by `results/human_blind_labels.sha256` before any live judge run (`BLOCKED.md` item 6) |
| Diagnostic suite review & outside native-speaker spot check verification | First pass covers all 60 items (50 forward + 10 reverse); the external bilingual review was not done for this submission | [24-item review queue](../analysis/diagnostic_reference_review.md) (`74af45e`, PR #14) |
| MQM error taxonomy annotation & summary table | Provisional: one primary tag for each of 280 beam-4 diagnostic hypotheses (250 forward, 30 reverse) | [Item tags and counts](../analysis/mqm_error_table.md) (`74af45e`, PR #14) |
| AI-assisted Turkish fluency and meaning spot check | 24 forward diagnostic items | [Spot check](../analysis/turkish_spot_check.md) (`74af45e`, PR #14) |
| Six contrast cases write-up | Four cases documented; the two judge cases record no judge verdict (the judge run is in `results/judge_run_status_2026-12-13.md`) | [Contrast cases](../analysis/six_contrast_cases.md) (`74af45e`, PR #14) |
| 5-slide presentation deck, slide outline & speaker script | Done: deck with speaker notes (all five slides timed for the two-minute talk); he merged the four PRs himself | PR #14 (`29ced52`: the deck, and the slide outline and speaker script rewritten from the scaffold versions in `8df99f3`), PR #15 (`b9bcd4c`), PR #16 (`2dc39f0`), PR #19 (`8b526f8`); [`CH2TR_Presentation.pptx`](../presentation/CH2TR_Presentation.pptx), [presentation README](../presentation/README.md). The speaker script file was removed from the final tree on 14 December 2026 (the deck's speaker notes hold the talk text); Raouf later revised the judge-status wording (PRs #22, #24, #26, #27) and fitted the outline and script to two minutes (PR #30) |
| NTREX-128 raw data in the repository | Done (14 Dec 2026): the Chinese (`zho-CN`) and Turkish files committed unmodified, with upstream commit, SHA-256, licence and citation; he merged the PR himself | PR #36 (`6692c17`); [`data/ntrex_raw/`](../data/ntrex_raw/README.md) |
| Authorship note for commit `fe6929b` | Done (14 Dec 2026): the commit-count section explains the `MDXFLAME23` account; he merged the PR himself | PR #35 (`c6cf4a9`); [commit counts](README.md#commit-counts) |
| NTREX-128 run input and its builder | Done (14 Dec 2026): `data/ntrex128_zh_tr.jsonl` (1,997 rows; SHA-256 equal to `data_sha256` in `results/ntrex128/MANIFEST.json`) and the standard-library builder `scripts/build_ntrex_jsonl.py`, whose `--check` mode rebuilds the file and compares it without writing; he merged the PR himself | PR #38 (`10fd507`); [`data/ntrex_raw/`](../data/ntrex_raw/README.md), [scripts README](../scripts/README.md) |
| `.mailmap` credit for commit `fe6929b` | Done (14 Dec 2026): `.mailmap` maps the `MDXFLAME23` identity to `afel6`, so `git log` and `git shortlog` credit the commit to Raouf; he merged the PR himself | PR #39 (`8e6c247`); [commit counts](README.md#commit-counts) |

The MQM table, spot check and contrast cases cover the team-authored diagnostics only, quote no FLORES+ text, and are
provisional: they are a separate stratum, never pooled with the FLORES+ headline results, and have had no independent
bilingual check. Raouf later made wording fixes to these files (`036faca`, PR #17).
