# Prediction & Run Manifest Contracts

## Translation Record (`outputs/translations/<system>/predictions.jsonl`)

```json
{
  "id": "flores_devtest_0001",
  "system": "nllb_pivot",
  "direction": "zh2tr",
  "hypothesis": "...",
  "intermediate_en": "...",
  "num_beams": 4,
  "latency_sec": 0.42
}
```

- `intermediate_en` is required (`string`, non-empty) for all pivot systems and `null`/omitted for direct systems.
- Every pivot run also writes `outputs/translations/<system>_intermediate_en.jsonl` (`{id, system, direction, intermediate_en}`).
- No record stores source or reference text (FLORES+ terms); scoring joins them by `id` from the gitignored `data/raw/` files. All `outputs/**/*.jsonl` are gitignored.

## Run Manifest (`outputs/translations/<system>/<split>/<beam>/run-manifest.json`)

```json
{
  "system": "nllb_direct",
  "model_id": "facebook/nllb-200-distilled-600M",
  "revision": "f8d333a098d1",
  "pipeline": "direct",
  "direction": "zh2tr",
  "decoding": {"num_beams": 4},
  "input_file": "data/raw/test_300.jsonl",
  "input_sha256": "...",
  "num_inputs": 300,
  "num_outputs": 300,
  "empty_outputs": 0,
  "source_copy_flags": 0,
  "timestamp_utc": "2026-12-08T00:00:00Z",
  "latency_summary": {"mean_sec": 0.35, "p50_sec": 0.31, "p95_sec": 0.62, "total_sec": 105.0}
}
```
