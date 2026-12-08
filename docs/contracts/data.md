# Data Contracts

## Split Records (`dev_997.jsonl`, `devtest_1012.jsonl`, `test_300.jsonl`)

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
- `"seed-from-research-report"` — Fixed seed example from the project specification.
- `"drafted-by-agent-pattern, unchecked"` — Drafted following the seed pattern; must be verified by Linguistics lead + outside native-speaker spot check before counting as verified diagnostics.
- `"verified-native-spotcheck"` — After external native-speaker verification.
