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

## Jev (TypeSafe AI) answer mapping (`LiveTypeSafeJudge`; not in the council)

Jev answers typed questions instead of writing JSON; the client maps them to the records above:
- `verdict` = `answers.verdict.choice` (a `choice` question over A/B/TIE/REVIEW); any other value is an error.
- `target_lang_ok_A`/`target_lang_ok_B` (Rounds 1–2) and `source_ref_conflict` (Round 3) = `noul >= 0.5` on yes/no (`noul`) questions.
- `errors_A`/`errors_B` = `[]`; `rationale` = e.g. `"Jev choice A (p=0.80; A=0.80 B=0.10 TIE=0.05 REVIEW=0.05); model jev-1.14.0"`; `conflict_note` = `"none"`, or e.g. `"Jev flags a source/reference conflict (p=0.83)."`.
- A missing answer, a wrong answer type, or a noul that is not a number in [0, 1] is an error, never a verdict.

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
