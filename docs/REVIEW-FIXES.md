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
| K3 human-only steps had no stop state | partial | Already correct: live judges exit 2 on a missing key; an offline mock dry run existed; BLOCKERS.md named Raouf for HF login. Changed: stop rule in `CONTRIBUTING.md` §7 and new `BLOCKED.md` (step, need, exact command); `check_env.py --check-gated-hf` now uses `HfApi.auth_check` on FLORES+ **and** COMETKiwi (`dataset_info` succeeded unauthenticated on the gated repo, a false positive; `auth_check` confirmed present in the pinned hub 0.36.2); a live `--dry-run` builds only the NIM judge; keys are read from the local gitignored env file, never asked for; full live runs need ≥ 50 hash-locked human labels; Phase 4 frozen criterion is `--dry-run --mock`, the live 10-item run is a separate gated step (`TEAM_TASKS.md`); every `huggingface-cli login` became `hf auth login`, labelled Raouf-only. |
| H1 'verified, do not correct' facts | partial | Already correct: no 'do not correct' section was built into the repo. Changed: dated `docs/decisions.md` facts entry (checked 2026-12-08; a contradicting live check means stop and report) and the same rule in `CONTRIBUTING.md` §7 and the `configs/judges.yaml` header; corrected facts applied (retired/unverified judge IDs via K2/M1–M3; README's 'verified on HF Hub' sentence scoped to translation and metric models; M4 below). |
| M4 sacreBLEU `flores200` 'keys on `zho_Hans`' | fixed | Checked in installed sacreBLEU 2.6.0: `flores200` is one SentencePiece model with no language-code input, and CH2TR never uses it. Removed the claim from `configs/evaluation/metrics.json` (frozen: bumped to `protocol_version` 1.1, no metric setting changed, PROTOCOL §7 bullet + decisions entry), `configs/datasets/flores_zh_tr.json`, README, `docs/dataset.md`, `docs/evaluation.md`, `docs/reproducibility.md`, and the old `decisions.md` clause. |
| H3 English-original confound unstated | fixed | Partly correct already: README kept devtest and diagnostic results in separate sections. Changed: dated `docs/decisions.md` entry (FLORES+ card: translations primarily from English; NTREX-128 source `newstest2019-src.eng.txt`), README Honest Limitations bullet, slide 11, PROTOCOL v1.1 §7 bullet; diagnostics are a separate stratum, never pooled (see H4). |
| H4 diagnostics pooled into headline and κ | partial | `compute_kappa_report` now computes every κ (swap, pairwise, Fleiss, human-vs-LLM) on devtest items only and puts diagnostics under `diagnostics_stratum`; human-vs-LLM κ gains a 95% CI and a construct note (`scripts/06_compute_kappa.py` unchanged). `04_eval_metrics.py` adds a `stratum` column, drops `diag_*`/`rev_*` unless `--score-diagnostics`, bootstraps devtest items only, and sorts by id so the paired bootstrap pairs by id. `gender_neutral` → `gender_loss` (diag_11–15). Drafting model not logged anywhere: **blocked** (`BLOCKED.md` item 8). **n/a:** the 'missing references' sub-claim; every diagnostic has `reference_tr` (diag_11's two-sentence record is M13). |
| H5 tr→zh hop 2 had no `>>cmn_Hans<<` token | fixed | `opus.py`: `OPUS_EN_ZH_TGT_TOKEN = ">>cmn_Hans<<"`, `MarianTranslator(target_token=...)` prefixes every input and fails at load if the token maps to `<unk>`; `03_run_opus_pivot.py` passes it for tr2zh hop 2 only. `base.py`: any zh-target output containing a high-frequency Traditional-only character stops the run (tripwire list, marked as such). Model cards checked 2026-12-08: en-zh lists `cmn_Hans` and requires `>>id<<`; tr-ar requires `>>ara<<` (noted in `docs/registration_payloads.md`). Tests cover the prefix, the vocab check, the CLI wiring and the fatal Traditional check. |
| Pins (review 'requirements pins') | fixed | Applied `datasets==5.0.1`, `numpy==1.26.4`, `protobuf==4.25.9`, `pytorch-lightning==2.6.6` (`anthropic>=2.18,<3` in K2; the rest were already pinned). **New finding:** the scaffold's `requirements.txt` was unsatisfiable (`uv pip compile`: unbabel-comet 2.2.7 needs numpy < 2, scipy 1.18.1 needs numpy ≥ 2); CI never installs it. `scipy` → 1.17.1 and `pandas` → 3.0.6 (newest numpy-1.26-compatible), mirrored in `requirements/dev.txt`. Resolved: full set on 3.12/Windows; dev set on 3.11/3.12 × Linux/Windows; fresh 3.11 and 3.12 venvs from `dev.txt` pass `pytest -q`. |
| M1 retired `claude-sonnet-4-5` offered | fixed | Removed from `configs/judges.yaml`; listed as do-not-use in `docs/decisions.md`. |
| M2 `gemini-2.5-flash-lite` | fixed | `gemini-3.5-flash-lite` (fallback `gemini-3.1-flash-lite`), no hard-coded default in `LiveGeminiJudge`, schema-constrained JSON, no temperature (ignored on 3.x). |
| M3 NIM slug/RPM stated as fact | fixed | `slug_status: unverified` + `slug_verified_on`; `05_run_judges.py` refuses live runs until verified; RPM note marked unofficial; `max_retries=6`. Slug choice is **blocked** on the team key. |

## Antigravity-owned files edited (minimal, line-level)

| File | Why |
|---|---|
| `README.md` | Judge row (K2/M2/M3/L11); HF login line labelled Raouf-only (K3); English-original confound bullet in Honest Limitations (H3); HF-verification sentence scoped and `flores200` claim removed (H1/M4). |
| `docs/registration_payloads.md` | `>>ara<<` token note on the tr-ar backup line (H5). |
| `tests/test_judging.py` | Three added κ tests (headline vs diagnostic stratum, human-vs-LLM CI, CI formula); existing tests unchanged (H4). |
| `BLOCKERS.md` | `hf auth login` + one-line pointer to `BLOCKED.md` (K3). |

## Deviations from the fix instructions

- Translation rows keep the existing field name `hypothesis` (the review's `hyp` was shorthand); `source` is removed.
- "Headline metrics and κ use the 250 devtest items only": κ and council verdicts use the 250 devtest items of `test_300`; automatic metrics use whatever devtest items the prediction file holds (the 250, or the full 1,012 the protocol already scores), always without diagnostics.
