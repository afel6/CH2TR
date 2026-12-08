# Data & Output Contracts

All JSONL artifacts exchanged between CH2TR modules must conform to the schemas below (validated by `src/ch2tr/schemas/`):

- [data.md](data.md) — FLORES+ split records, `test_300.jsonl`, diagnostic records, and `leakage_audit.json`.
- [predictions.md](predictions.md) — Translation outputs, intermediate English pivot logs, and `run-manifest.json`.
- [judgments.md](judgments.md) — Round 1–3 judge JSONLs, council aggregation, human blind labels, and `kappa_report.json`.
