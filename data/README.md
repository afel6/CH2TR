# Data Directory

- `diagnostics/zh_tr_diagnostics.jsonl` — 50 primary diagnostic items (10 categories × 5). Contains 10 fixed seed items (`seed-from-research-report`) and 40 drafted items marked `drafted-by-agent-pattern, unchecked` pending native-speaker spot check. Categories include `gender_loss` (Chinese 她/他 → Turkish gender-neutral `o`; renamed from `gender_neutral`). These items are Chinese-original and form a separate stratum: never pooled into headline results.
  - **Drafting model:** not logged by the scaffolding agent. Raouf records it here (`BLOCKED.md` item 8): `drafting model: <not yet recorded>`. Needed for the self-preference check against the Gemini judge.
- `diagnostics/zh_tr_diagnostics_reverse.jsonl` — 10 reverse-only diagnostic items (`tr → zh`: gender × 4, kinship reverse × 3, politeness reverse × 3).
- `splits/` — Frozen split metadata (`*.ids.jsonl`: ids + SHA-256 of source/reference, no text), NTREX-128 verified filenames, and OPUS zh–tr corpus inventory (`-text` in `.gitattributes`).
- `leakage_audit.json` — Frozen SHA-256 zero-overlap audit certificate (`-text` in `.gitattributes`).
- `raw/` — **Gitignored.** Local FLORES+ exports (`dev_997.jsonl`, `devtest_1012.jsonl`, `test_300.jsonl`) are generated locally by `scripts/01_prepare_flores.py` and never committed.
