# Evaluation Outputs & Blinded Human Annotation Template

## Files

- `human_blind_template.csv` — **Blank template** (100 rows: 60 FLORES+ devtest slots `devtest_001`–`devtest_060` + 40 diagnostic slots `diag_001`–`diag_040`). No labels are filled in yet.
- `human_blind_labels.jsonl` — Created after Raşit Isaoglu (`Rxd3`) completes the blinded annotations and exports them for `scripts/06_compute_kappa.py`.

## Blinded Annotation Protocol (Raşit Isaoglu — Hop-2 & Monolingual Turkish)

Because no team member reads Chinese, Raşit Isaoglu (`Rxd3`), the team's linguistics lead and a native Turkish speaker, performs two strictly scoped evaluations on 100 blinded items (60 devtest + 40 diagnostic). He is a team member, not an independent external annotator. The annotator changed from Raouf to Raşit on 2026-12-12 (team decision).

1. **Hop-2 (`en → tr`) Adequacy Check:** Given the pivot's `intermediate_en` and the two blinded Turkish outputs (`candidate_A`, `candidate_B` with randomized system assignment), assess whether the Turkish translation faithfully preserves the English intermediate meaning without omission, addition, or semantic distortion.
2. **Monolingual Turkish Fluency & Grammar Check:** Rate `candidate_A` and `candidate_B` independently on a 1–5 scale for Turkish grammar, agglutinative morphology (case, tense, evidential `-miş`, agreement), register consistency, and naturalness.
3. **Overall Blind Verdict:** Choose one of `A`, `B`, `TIE`, or `REVIEW` (never force a choice on ambiguous items).

## Rules

- Do **not** inspect system identities (`DIRECT` vs. `PIVOT`) until after all 100 annotations are finalized and locked.
- Back-translation is triage **only**, never a score.
- An external native Chinese–Turkish spot-checker separately validates 20–30 items (including agent-drafted diagnostics and contested cases).
- Export completed labels to `evals/human_blind_labels.jsonl` using the schema in `docs/contracts/judgments.md` (`id`, `annotator`, `scope`, `verdict_system`, `notes`) so `scripts/06_compute_kappa.py` computes human-vs-LLM κ.
