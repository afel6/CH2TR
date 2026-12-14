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

Every row also carries `model`, `direction` (`zh-tr` | `tr-zh`), `prompt_version` (`v1` | `v2` | `v1-batch` | `v1-batch-terse`; the last two put several items in one call, see `docs/judging.md` §3), `verdict_system`
and `attempts` (calls used, 1..`max_attempts`). A rationale that copies input text is replaced by
`"[redacted: the rationale quoted input text]"` with `rationale_redacted: true`.

With prompt version **v2** (proposed PROTOCOL v1.2, Mohamed, 2026-12-10) the reply fields change:
Rounds 1–2 use `error_codes_A` / `error_codes_B` (lists of codes from `ch2tr.schemas.validators.ERROR_CODES`, no
repeats) instead of the free-text `errors_A` / `errors_B`; Round 3 uses `conflict_types` (codes from
`CONFLICT_TYPES`) instead of `conflict_note`, and `source_ref_conflict` must be `true` exactly when `conflict_types`
is non-empty. A reply may be a single fenced block (```json … ```), which is unwrapped; any other text around the
object is invalid. Duplicate keys, refusals and cut-off replies are invalid.

Valid `verdict` values: `"A"`, `"B"`, `"TIE"`, `"REVIEW"`.
Remapped system labels (before computing swap consistency): `"DIRECT"`, `"PIVOT"`, `"TIE"`, `"REVIEW"`.

A reply that is not valid JSON (`NaN`/`Infinity` included), fails the round schema (a key outside the schema
included), or raises in the client is re-sent (same prompt) up to `council.max_attempts` times
(`configs/judges.yaml`, default 3).

While a run is in progress each judge-round is written as `partial_round<n>_<judge>.jsonl`. Only after every round
succeeded and `council.jsonl` is written are they renamed to `round<n>_<judge>.jsonl`. Rows are appended to the
partial file one at a time (checkpoint). If every attempt of a call fails, the run stops with exit 2 and a safe failure
code (never the reply or the provider's message): the failing judge-round's judged rows stay in its
`partial_round<n>_<judge>.jsonl`, every earlier judge-round stays a `partial_*` file, no `council.jsonl` is written,
and `run_manifest.json` says `status: incomplete` with `failure: {judge, round, item_id, attempts, code}`.
`05_run_judges.py --resume <run dir>` continues it when input, config, prompts, judges (name, model and settings other than `base_url`) and mode are identical. `scripts/06_compute_kappa.py`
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
  "source_ref_conflict_any": false,
  "direction": "zh-tr",
  "r3_preference_change": false,
  "position_inconsistent_judges": ["gemini_judge"],
  "needs_human_review": false,
  "review_reasons": []
}
```

- `stratum`: `diagnostics` for `diag_*`/`rev_*` ids, else `devtest`. `judges`: the judges that judged the item.
  FLORES+ devtest rows have only `nim_judge` and `claude_judge` (Gemini never sees FLORES+), so a 1–1 split is
  `REVIEW`; diagnostics take 2 of 3.
- `r<n>_council`: the label with at least 2 of that round's votes (the single vote on a 1-judge dry run); `REVIEW`
  when no label has 2 votes (a 3-way or 1–1 split) or on 2+ `REVIEW` votes.
- `final`: `r1_council` when it equals `r2_council`, else `REVIEW` (Round 1↔2 flip).
- `source_ref_conflict_any`: `true` when any Round 3 judge set `source_ref_conflict`.
- `final` is the reference-free decision; `r3_council` is the reference-aware one, kept beside it.
  `r3_preference_change`: they differ (Round 3 votes present).
- `position_inconsistent_judges`: judges whose own Round 1 and Round 2 system labels differ.
- `review_reasons`: codes from `council.REVIEW_REASON_CODES` (`round<n>_split`, `round<n>_review_votes`,
  `direct_pivot_reversal`, `tie_preference_disagreement`, `position_flip_to_review`, `source_ref_conflict`,
  `reference_aware_disagrees`, `missing_votes`). `needs_human_review`: `final` is `REVIEW`, or a conflict, or a
  Round 3 preference change.
- A judge that should have voted but did not, or voted twice, stops the run (exit 2): never a `REVIEW` verdict.

## Run Manifest (`outputs/judgments/<run_id>/run_manifest.json`)

Written atomically at start (`in_progress`), on a stop (`incomplete`) and at the end (`complete`). Non-sensitive
fields only: `run_id`, `created_utc`, `finished_utc`, `duration_sec`, `status`, `mode` (`mock` | `live`), `direction`,
`git_commit`, `protocol_version`, `prompt_version`, `prompt_template_sha256` (per round), `items_sha256`,
`config_sha256`, `input_file_sha256`, `judges` (`name`, `provider`, `model`, `flores_allowed`, `settings`, `role`),
`rounds`, `max_attempts`, `expected_item_ids`, `expected_counts`, `completed_counts`, `retry_counts`, `withheld_items`,
`human_labels_sha256` (live full runs), `output_sha256`, `total_records`, `failure` (stopped runs), `judge_workers`,
`judge_max_rpm`, `judge_batch_size` (the latest session's), `resumed_utc` and `git_commit_at_resume` (resumed runs), and
`sessions`: one entry per start and resume (`utc`, `git_commit`, `workers`, `max_rpm`, `batch_size`). The whole
`outputs/judgments/` tree is gitignored.

## Published outputs of `scripts/06_compute_kappa.py`

Only for a `complete` live run whose outputs still match the manifest (mock runs write `*.MOCK.*` files inside the
run dir and are refused under `results/` and `figures/`):

- `results/kappa_report.json` (zh→tr) / `results/kappa_report_tr-zh.json`: statistics only (see `docs/judging.md` §7).
- `results/review_queue.csv` / `results/review_queue_tr-zh.csv`: `id, direction, stratum, final, r3_council,
  review_reasons` for every `needs_human_review` item. No text.
- `results/judgments_safe/<run_id>.json`: allowlisted export (`ch2tr.judging.export`): safe manifest fields, judge
  names/providers/models, and per row only `id, round, judge, model, direction, prompt_version, verdict,
  verdict_system, target_lang_ok_A/B, error_codes_A/B, source_ref_conflict, conflict_types, prompt_sha256, attempts,
  rationale_redacted`, each kept only when its value has the expected shape. Rationales, `errors_A/B` and
  `conflict_note` are never exported.
- `figures/judging[_tr-zh]/*.png`: each states direction, stratum and n.

## Human Blind Labels (`evals/human_blind_labels.jsonl`)

```json
{
  "id": "flores_devtest_0001",
  "annotator": "Rxd3",
  "scope": "hop2_en_to_tr_and_monolingual_tr",
  "verdict_system": "DIRECT",
  "notes": "..."
}
```

Export writes exactly the record above. Labels are produced only by `scripts/human_blind_labels.py export`, or by `reconstruct` when the key file is missing (`evals/README.md`); both also write the lock `results/human_blind_labels.sha256` (the SHA-256 of the labels file). In the committed labels (2026-12-13) `notes` is empty in every record: the free-text notes are withheld because some quote candidate text.

### Unblinding key

`scripts/human_blind_labels.py build-key` draws the 100 blind slots and writes the key, a JSON file (default `~/ch2tr_private/human_blind_key.json`, outside the repo). It holds `schema_version`, `created_utc`, `template_sha256`, `paired_sha256`, `delimiter` and one entry per slot: `slot_id`, `split_group`, `item_id`, `A` and `B` (`DIRECT` or `PIVOT`), `candidate_A_sha256`, `candidate_B_sha256` and `identical`. The hashes are `sha256_text` of the stripped candidate; the key holds no translation text.

Mohamed holds the key. It is never committed: the tool refuses a path inside a git work tree unless git ignores it, and `.gitignore` covers `*blind_key*`. The annotator does not see it until the labels are exported and locked.

## Jev (TypeSafe AI) answer mapping (`ch2tr.judging.jev`; not in the council)

Jev answers typed questions instead of writing JSON; `LiveTypeSafeJudge` maps them to the records above:
- `verdict` = `answers.verdict.choice` (a `choice` question over A/B/TIE/REVIEW); any other value is an error.
- `target_lang_ok_A`/`target_lang_ok_B` (Rounds 1–2) and `source_ref_conflict` (Round 3) = `noul >= 0.5` on yes/no (`noul`) questions.
- `errors_A`/`errors_B` = `[]`; `rationale` = e.g. `"Jev choice A (p=0.80; A=0.80 B=0.10 TIE=0.05 REVIEW=0.05); model jev-1.14.0"`; `conflict_note` = `"none"`, or e.g. `"Jev flags a source/reference conflict (p=0.83)."`.
- A missing answer, a wrong answer type, or a noul that is not a number in [0, 1] is an error, never a verdict.
- `JevJudge` appends one row per call to the git-ignored usage log `outputs/judgments/jev_usage.jsonl`: `started_utc`, `round`, `ok`, and either `model`, `input_tokens`, `output_tokens`, `attempts` or the error class name. No prompt or reply text.
