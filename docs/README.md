# CH2TR Documentation

- [Dataset Card](dataset.md) — FLORES+ (`cmn_Hans` / `tur_Latn`), NTREX-128, OPUS inventory, leakage audit, and the `cmn_Hans` trap.
- [Evaluation Protocol & Metrics](evaluation.md) — sacreBLEU (`13a` vs `--tokenize zh`), chrF++, METEOR, COMET-da (OOD caveat), COMETKiwi, paired bootstrap CIs.
- [Error Analysis & MQM Taxonomy](error_analysis.md) — MQM categories, diagnostic suite methodology, and contrast cases.
- [Reproducibility Guide](reproducibility.md) — Python version pinning (3.11–3.12), pinned package versions, hardware notes, and fresh-clone commands.
- [Decision Log](decisions.md) — Dated architectural and experimental decisions with primary-source evidence.
- [Data & Output Contracts](contracts/README.md) — JSONL schemas for datasets, translations, and judge outputs.
