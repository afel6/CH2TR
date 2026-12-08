# Judge & Kappa Contracts

## Round 1 & Round 2 Judge Record (`outputs/judgments/<run_id>/round1_<judge>.jsonl`)

```json
{
  "id": "flores_devtest_0001",
  "round": 1,
  "judge": "claude_judge",
  "mapping": {"A": "DIRECT", "B": "PIVOT"},
  "prompt_sha256": "<sha256 of the exact prompt; the prompt text itself is never stored>",
  "verdict": "A",
  "target_lang_ok_A": true,
  "target_lang_ok_B": true,
  "errors_A": [],
  "errors_B": ["evidentiality lost"],
  "rationale": "Two-sentence explanation."
}
```

## Round 3 Judge Record (`outputs/judgments/<run_id>/round3_<judge>.jsonl`)

```json
{
  "id": "flores_devtest_0001",
  "round": 3,
  "judge": "claude_judge",
  "mapping": {"A": "DIRECT", "B": "PIVOT"},
  "prompt_sha256": "<sha256 of the exact prompt>",
  "verdict": "A",
  "source_ref_conflict": false,
  "conflict_note": "none",
  "rationale": "Two-sentence explanation."
}
```

Valid `verdict` values: `"A"`, `"B"`, `"TIE"`, `"REVIEW"`.
Remapped system labels (before computing swap consistency): `"DIRECT"`, `"PIVOT"`, `"TIE"`, `"REVIEW"`.

## Human Blind Labels (`evals/human_blind_labels.jsonl`)

```json
{
  "id": "flores_devtest_0001",
  "annotator": "afel6",
  "scope": "hop2_en_to_tr_and_monolingual_tr",
  "verdict_system": "DIRECT",
  "notes": "..."
}
```
