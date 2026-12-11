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

A reply that is not valid JSON (`NaN`/`Infinity` included), fails the round schema (a key outside the schema
included), or raises in the client is re-sent (same prompt) up to `council.max_attempts` times
(`configs/judges.yaml`, default 3).

While a run is in progress each judge-round is written as `partial_round<n>_<judge>.jsonl`. Only after every round
succeeded and `council.jsonl` is written are they renamed to `round<n>_<judge>.jsonl`. If every attempt of a call
fails, the run stops with exit 2: the failing judge-round's judged rows go to its `partial_round<n>_<judge>.jsonl`,
every earlier judge-round stays a `partial_*` file, and no `council.jsonl` is written. `scripts/06_compute_kappa.py`
refuses (exit 2) a directory that holds any `partial_*` file. Like every `outputs/**/*.jsonl`, partial files are
gitignored (their rationales can quote FLORES+ text).

## Council Verdict (`outputs/judgments/<run_id>/council.jsonl`)

One row per input item, in input order (none dropped), written by `scripts/05_run_judges.py` after all rounds.
System labels only; no prompt, source or reference text.

```json
{
  "id": "diag_01",
  "stratum": "diagnostics",
  "judges": ["nim_judge", "claude_judge", "gemini_judge"],
  "r1_votes": {"nim_judge": "DIRECT", "claude_judge": "DIRECT", "gemini_judge": "PIVOT"},
  "r2_votes": {"nim_judge": "DIRECT", "claude_judge": "DIRECT", "gemini_judge": "DIRECT"},
  "r3_votes": {"nim_judge": "DIRECT", "claude_judge": "TIE", "gemini_judge": "DIRECT"},
  "r1_council": "DIRECT",
  "r2_council": "DIRECT",
  "r3_council": "DIRECT",
  "final": "DIRECT",
  "source_ref_conflict_any": false
}
```

- `stratum`: `diagnostics` for `diag_*`/`rev_*` ids, else `devtest`. `judges`: the judges that judged the item.
  FLORES+ devtest rows have only `nim_judge` and `claude_judge` (Gemini never sees FLORES+), so a 1–1 split is
  `REVIEW`; diagnostics take 2 of 3.
- `r<n>_council`: the label with at least 2 of that round's votes (the single vote on a 1-judge dry run); `REVIEW`
  when no label has 2 votes (a 3-way or 1–1 split) or on 2+ `REVIEW` votes.
- `final`: `r1_council` when it equals `r2_council`, else `REVIEW` (Round 1↔2 flip).
- `source_ref_conflict_any`: `true` when any Round 3 judge set `source_ref_conflict`.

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
