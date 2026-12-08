# Review fixes — `fix/claude-review-round`

Fixes for the findings in `CH2TR_antigravity_prompt_review.md` (review of the Antigravity master prompt, 2026-12-08),
checked against the **built scaffold** at `b8f195d` before any change. Work happened in a separate git worktree
(`../CH2TR-review-fix`) on branch `fix/claude-review-round`, so Antigravity's checkout of `main` was never touched.
Nothing was pushed.

Status: **fixed** = changed here; **n/a** = already correct in the scaffold (not changed); **partial** = part was
already correct, the rest changed; **blocked** = needs Raouf (see `BLOCKED.md`).

## Per finding

| Finding | Status | What changed (or why not) |
|---|---|---|
| K2 Claude judge `temperature=0` fails on `anthropic` 2.x | fixed | `anthropic>=2.18,<3`; Claude `claude-haiku-5-5` (fallback `claude-haiku-4-5-20251001`), no sampling params, thinking disabled, structured outputs (`output_config` JSON schema from `judgment_json_schema`); refusal/max_tokens raise; SDK retries. Tests bind the request to the installed SDK signature. PROTOCOL v1.1 §6/§7, decisions entry. |
| K1 FLORES+ re-hosting / free-tier judges | partial | Already correct in the scaffold: FLORES text written only to gitignored `data/raw/`, judgment rows held no prompt text. Changed: `01_prepare_flores.py` now writes `data/splits/*.ids.jsonl` (`{id, split, sha256_src, sha256_ref}`); prediction and intermediate rows no longer carry `source`; judgment rows add `prompt_sha256`; `.gitignore` covers `outputs/**/*.jsonl`; judge `--input` defaults to `outputs/judgments/paired_test_300.jsonl`; `six_contrast_cases.md` and CONTRIBUTING limit quoted text to `diag_*`; `free-tier` wording dropped from decisions. Gemini/NIM live runs refuse until Raouf records `data_use_decision` — the billing decision itself is **blocked** on Raouf. |
| M1 retired `claude-sonnet-4-5` offered | fixed | Removed from `configs/judges.yaml`; listed as do-not-use in `docs/decisions.md`. |
| M2 `gemini-2.5-flash-lite` | fixed | `gemini-3.5-flash-lite` (fallback `gemini-3.1-flash-lite`), no hard-coded default in `LiveGeminiJudge`, schema-constrained JSON, no temperature (ignored on 3.x). |
| M3 NIM slug/RPM stated as fact | fixed | `slug_status: unverified` + `slug_verified_on`; `05_run_judges.py` refuses live runs until verified; RPM note marked unofficial; `max_retries=6`. Slug choice is **blocked** on the team key. |

## Antigravity-owned files edited (minimal, line-level)

| File | Why |
|---|---|
| `README.md` | Judge row (K2/M2/M3/L11). |

## Deviations from the fix instructions

- Translation rows keep the existing field name `hypothesis` (the review's `hyp` was shorthand); `source` is removed.
