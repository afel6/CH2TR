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
| Hop-2 (en→tr) & monolingual Turkish blind labels (100 items: 60 devtest + 40 diagnostic) as the blind annotator: the team's linguistics lead and a native Turkish speaker; a team member, not an independent external annotator | Done (13 Dec 2026): blind annotation of all 100 pairs complete (annotator since 2026-12-12, team decision); he never saw the key or the A/B mapping; the 60 FLORES+ devtest pairs are the headline. The verdicts are monolingual Turkish: the separate hop-2 pass against the intermediate English was not run | Protocol in `evals/README.md`; labels in `evals/human_blind_labels.jsonl`, hash-locked by `results/human_blind_labels.sha256` before any live judge run (`BLOCKED.md` item 6) |
| Diagnostic suite review & outside native-speaker spot check verification | First pass covers all 60 items (50 forward + 10 reverse); external bilingual review pending | [24-item review queue](../analysis/diagnostic_reference_review.md) |
| MQM error taxonomy annotation & summary table | Provisional: one primary tag for each of 280 beam-4 diagnostic hypotheses (250 forward, 30 reverse) | [Item tags and counts](../analysis/mqm_error_table.md) |
| AI-assisted Turkish fluency and meaning spot check | 24 forward diagnostic items | [Spot check](../analysis/turkish_spot_check.md) |
| Six contrast cases write-up | Four cases documented; the two judge cases remain unfilled (post-deadline single-judge NIM run is uncalibrated; multi-judge council not run) | [Contrast cases](../analysis/six_contrast_cases.md) |
| 5-slide presentation deck & speaker script | Done: deck with speaker notes (all five slides timed for the two-minute talk) | [`CH2TR_Presentation.pptx`](../presentation/CH2TR_Presentation.pptx), [presentation README](../presentation/README.md) |

The MQM table, spot check and contrast cases cover the team-authored diagnostics only, quote no FLORES+ text, and are
provisional: they are a separate stratum, never pooled with the FLORES+ headline results, and await the independent
bilingual check.
