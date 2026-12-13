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
| 12-slide presentation deck & speaker script (`presentation/`) | In progress | Deck not yet in the repository |

The diagnostic-suite review, the MQM table and the six contrast cases are not part of this submission: diagnostic-suite
results are not reported (team decision, 12 Dec 2026), and `analysis/mqm_error_table.md` and
`analysis/six_contrast_cases.md` are templates only.
