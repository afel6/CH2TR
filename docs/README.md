# CH2TR Documentation

- [Dataset Card](dataset.md): FLORES+ (`cmn_Hans` / `tur_Latn`), NTREX-128, the unpopulated OPUS zh–tr placeholder (no OPUS corpus is used), leakage audit, and the `cmn_Hans` trap.
- [Evaluation Protocol & Metrics](evaluation.md): sacreBLEU (`13a` vs `--tokenize zh`), chrF++, METEOR, COMET-da (OOD caveat), COMETKiwi, paired bootstrap CIs.
- [Translation Results (Omar Alzyod)](MEMBER3_TRANSLATION_RESULTS.md): translation runs, decoding ablation, paired bootstrap with Holm correction, speed and memory, figures.
- [Judge Council](judging.md): design, dataset protection, statistics and offline tests of the LLM judge council.
- [Live Judge Runbook](JUDGE_RUNBOOK.md): the procedure for the live judge run (the council run was not executed; a single-judge NIM run finished all three rounds).
- [Error Analysis & MQM Taxonomy](error_analysis.md): MQM categories and contrast-case types, and a summary of the provisional, diagnostics-only review in `analysis/` (no independent bilingual check yet).
- [Open Items & Judge-Run Steps](open-items.md): open items with owners (moved from `BLOCKED.md` with the same numbers) and the exact judge-run steps.
- [Reproducibility Guide](reproducibility.md): Python version pinning (3.11–3.12), pinned package versions, seeds, hardware notes, fresh-clone commands and the full pipeline.
- [Decision Log](decisions.md): dated scope, data, model and evaluation decisions with primary-source evidence.
- [Data & Output Contracts](contracts/README.md): JSONL schemas for datasets, translations, and judge outputs.
- [NTREX-128 second test set](../results/ntrex128/README.md): exploratory results on NTREX-128, both directions (scores and hashes only).
