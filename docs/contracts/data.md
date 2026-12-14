# Data Contracts

## Committed Split Files (`data/splits/{dev_997,devtest_1012,test_300}.ids.jsonl`)

Written by `scripts/01_prepare_flores.py`; ids and text hashes only, so the public repo never re-hosts FLORES+ text.

```json
{"id": "flores_devtest_0001", "split": "devtest", "sha256_src": "<sha256 of source_zh>", "sha256_ref": "<sha256 of reference_tr>"}
```

## Local Split Records (gitignored `data/raw/{dev_997,devtest_1012,test_300}.jsonl`)

```json
{
  "id": "flores_devtest_0001",
  "flores_id": 0,
  "split": "devtest",
  "source_zh": "...",
  "reference_tr": "...",
  "reference_en": "...",
  "domain": "wikinews",
  "topic": "...",
  "length_bucket": "medium",
  "origin": "flores_devtest_stratified"
}
```

## Diagnostic Records (`data/diagnostics/zh_tr_diagnostics*.jsonl`)

```json
{
  "id": "diag_01",
  "category": "semantic_reversal",
  "source_zh": "博物馆把这幅画借给了市政府。",
  "reference_tr": "Müze bu tabloyu belediyeye ödünç verdi.",
  "phenomenon": "ba-construction disposal marker",
  "failure_mode": "把 disposal marker misparsed as the municipality lending to the museum.",
  "authorship": "seed-from-research-report"
}
```

Valid `authorship` values:
- `"seed-from-research-report"` — Fixed seed example from the team's planning research report (not part of this repository).
- `"drafted-by-agent-pattern, unchecked"` — Drafted following the seed pattern; must be verified by Linguistics lead + outside native-speaker spot check before counting as verified diagnostics.
- `"verified-native-spotcheck"` — After external native-speaker verification.

In `zh_tr_diagnostics_reverse.jsonl` (`tr → zh`) the keys keep the primary file's names but the roles swap (review L9): `reference_tr` is the Turkish **source** and `source_zh` the Chinese **reference**. They were not renamed to `source_tr` / `reference_zh`, which would need a second schema and loader for 10 rows.

## Leakage Audit (`data/leakage_audit.json`, audit v1.1)

Written by `scripts/01_prepare_flores.py` (`audit_all_pairs`): `certificate` (`PENDING` | `ZERO_OVERLAP_VERIFIED` | `LEAKAGE_DETECTED`), `counts_checked` (`train_or_val`, `devtest`, `diagnostics_primary`, `diagnostics_reverse`), `pairs.dev_vs_devtest` and `pairs.diagnostics_vs_dev_devtest` (each with `exact_overlaps_found`, `ngram_overlaps_found`, `cross_split_overlaps`), `tuning_set`, `text_normalisation` (`NFC`) and `overlaps_found`. `verify_submission.py` rejects a `ZERO_OVERLAP_VERIFIED` certificate with `train_or_val == 0`.
