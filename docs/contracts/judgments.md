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

Export writes exactly the record above. Labels are produced only by `scripts/human_blind_labels.py export`, which also writes the lock `results/human_blind_labels.sha256` (the SHA-256 of the labels file).

### Unblinding key

`scripts/human_blind_labels.py build-key` draws the 100 blind slots and writes the key, a JSON file (default `~/ch2tr_private/human_blind_key.json`, outside the repo). It holds `schema_version`, `created_utc`, `template_sha256`, `paired_sha256`, `delimiter` and one entry per slot: `slot_id`, `split_group`, `item_id`, `A` and `B` (`DIRECT` or `PIVOT`), `candidate_A_sha256`, `candidate_B_sha256` and `identical`. The hashes are `sha256_text` of the stripped candidate; the key holds no translation text.

Mohamed holds the key. It is never committed: the tool refuses a path inside a git work tree unless git ignores it, and `.gitignore` covers `*blind_key*`. The annotator does not see it until the labels are exported and locked.
