# Review fixes — `fix/claude-review-round`

Fixes for the findings in `CH2TR_antigravity_prompt_review.md` (review of the Antigravity master prompt, 2026-12-08),
checked against the **built scaffold** at `b8f195d` before any change. Work happened in a separate git worktree
(`../CH2TR-review-fix`) on branch `fix/claude-review-round`, so Antigravity's checkout of `main` was never touched.
Nothing was pushed.

Status: **fixed** = changed here; **n/a** = already correct in the scaffold (not changed); **partial** = part was
already correct, the rest changed; **blocked** = needs the owner named in `BLOCKED.md`.

## Raouf's decisions (2026-12-08)

1. **No billed or paid Gemini; FLORES+ never goes to Gemini, on any tier.** Decided, so `BLOCKED.md` item 1 is
   closed. The Gemini judge runs on the free tier and sees only the team's own diagnostics. Enforced in code and
   config, not only in prose:
   - `LiveGeminiJudge.flores_allowed = False` is a class constant, not a config switch.
   - `items_for_judge` fails closed: any judge that does not declare `flores_allowed = True` gets only
     `diag_*`/`rev_*` ids whose (source, reference) pair is in `data/diagnostics/`. A diagnostic id carrying other
     text stops the run before any call.
   - `configs/judges.yaml` records the decision and `items: team_diagnostics_only`; live runs refuse if that value
     changes.
   - On FLORES+ items the council is NIM + Claude: both must agree, and a 1–1 split is `REVIEW`. Kappa drops
     Gemini from the headline stratum.
   - README, slide and doc examples quote only team diagnostics, checked by
     `tests/test_gemini_flores_guard.py`.
   - Not enforceable in code: FLORES+ files must not be opened with a Gemini-backed coding assistant
     (CONTRIBUTING §5).
2. **Hugging Face gated terms and login belong to the data owners, never an agent and never Raouf.** Almutesim
   (`Sam-Ali23`, Data) handles FLORES+ and Abdullah (`abdu3061`, Metrics) handles COMETKiwi, each on their own
   account (`BLOCKED.md` items 4a/4b). This corrects the K3 wording everywhere: BLOCKED, BLOCKERS, CONTRIBUTING,
   TEAM_TASKS, SUBMISSION, README, `docs/`, and the code messages (`GATED_REPO_OWNERS` in `env.py`).

## Per finding

38 findings (K1–K3, H1–H7, M1–M13, L1–L15), one row each, plus one row for the requirements pins: 22 fixed, 1 fixed / blocked (H7), 9 partial, 6 n/a.

| Finding | Status | What changed (or why not) |
|---|---|---|
| K2 Claude judge `temperature=0` fails on `anthropic` 2.x | fixed | `anthropic>=2.18,<3`; Claude `claude-haiku-5-5` (fallback `claude-haiku-4-5-20251001`), no sampling params, thinking disabled, structured outputs (`output_config` JSON schema from `judgment_json_schema`); refusal/max_tokens raise; SDK retries. Tests bind the request to the installed SDK signature. PROTOCOL v1.1 §6/§7, decisions entry. |
| K1 FLORES+ re-hosting / free-tier judges | partial | Already correct in the scaffold: FLORES text written only to gitignored `data/raw/`, judgment rows held no prompt text. Changed: `01_prepare_flores.py` now writes `data/splits/*.ids.jsonl` (`{id, split, sha256_src, sha256_ref}`); prediction and intermediate rows no longer carry `source`; judgment rows add `prompt_sha256`; `.gitignore` covers `outputs/**/*.jsonl`; judge `--input` defaults to `outputs/judgments/paired_test_300.jsonl`; `six_contrast_cases.md` and CONTRIBUTING limit quoted text to `diag_*`; `free-tier` wording dropped from decisions. **Gemini: decided by Raouf (2026-12-08):** no billed Gemini, and FLORES+ never goes to Gemini on any tier. The Gemini judge sees team diagnostics only, enforced in `council.py` and `configs/judges.yaml` (see above). NIM data use is still **blocked** (`BLOCKED.md` item 3, Raouf). |
| K3 human-only steps had no stop state | partial | Already correct: live judges exit 2 on a missing key; an offline mock dry run existed; BLOCKERS.md listed the HF login step (it named Raouf, which was wrong; corrected below). Changed: stop rule in `CONTRIBUTING.md` §7 and new `BLOCKED.md` (step, need, exact command); `check_env.py --check-gated-hf` now uses `HfApi.auth_check` on FLORES+ **and** COMETKiwi (`dataset_info` succeeded unauthenticated on the gated repo, a false positive; `auth_check` confirmed present in the pinned hub 0.36.2); a live `--dry-run` builds only the NIM judge; keys are read from the local gitignored env file, never asked for; full live runs need ≥ 50 hash-locked human labels; Phase 4 frozen criterion is `--dry-run --mock`, the live 10-item run is a separate gated step (`TEAM_TASKS.md`); every `huggingface-cli login` became `hf auth login`. **Corrected per Raouf (2026-12-08):** the login and gated terms belong to the data owners on their own accounts, Almutesim for FLORES+ and Abdullah for COMETKiwi, never an agent and never Raouf. `BLOCKED.md` gains an owner column, items 4a/4b and item 10, and its stop rule now says "exact command for that owner". The code messages name the owner. |
| H1 'verified, do not correct' facts | partial | Already correct: no 'do not correct' section was built into the repo. Changed: dated `docs/decisions.md` facts entry (checked 2026-12-08; a contradicting live check means stop and report) and the same rule in `CONTRIBUTING.md` §7 and the `configs/judges.yaml` header; corrected facts applied (retired/unverified judge IDs via K2/M1–M3; README's 'verified on HF Hub' sentence scoped to translation and metric models; M4 below). |
| M4 sacreBLEU `flores200` 'keys on `zho_Hans`' | fixed | Checked in installed sacreBLEU 2.6.0: `flores200` is one SentencePiece model with no language-code input, and CH2TR never uses it. Removed the claim from `configs/evaluation/metrics.json` (frozen: bumped to `protocol_version` 1.1, no metric setting changed, PROTOCOL §7 bullet + decisions entry), `configs/datasets/flores_zh_tr.json`, README, `docs/dataset.md`, `docs/evaluation.md`, `docs/reproducibility.md`, and the old `decisions.md` clause. |
| H3 English-original confound unstated | fixed | Partly correct already: README kept devtest and diagnostic results in separate sections. Changed: dated `docs/decisions.md` entry (FLORES+ card: translations primarily from English; NTREX-128 source `newstest2019-src.eng.txt`), README Honest Limitations bullet, slide 11, PROTOCOL v1.1 §7 bullet; diagnostics are a separate stratum, never pooled (see H4). |
| H4 diagnostics pooled into headline and κ | partial | `compute_kappa_report` now computes every κ (swap, pairwise, Fleiss, human-vs-LLM) on devtest items only and puts diagnostics under `diagnostics_stratum`; human-vs-LLM κ gains a 95% CI and a construct note (`scripts/06_compute_kappa.py` unchanged). `04_eval_metrics.py` adds a `stratum` column, drops `diag_*`/`rev_*` unless `--score-diagnostics`, bootstraps devtest items only, and sorts by id so the paired bootstrap pairs by id. `gender_neutral` → `gender_loss` (diag_11–15). Drafting model not logged anywhere: **blocked** (`BLOCKED.md` item 8). **n/a:** the 'missing references' sub-claim; every diagnostic has `reference_tr` (diag_11's two-sentence record is M13). |
| H5 tr→zh hop 2 had no `>>cmn_Hans<<` token | fixed | `opus.py`: `OPUS_EN_ZH_TGT_TOKEN = ">>cmn_Hans<<"`, `MarianTranslator(target_token=...)` prefixes every input and fails at load if the token maps to `<unk>`; `03_run_opus_pivot.py` passes it for tr2zh hop 2 only. `base.py`: any zh-target output containing a high-frequency Traditional-only character stops the run (tripwire list, marked as such). Model cards checked 2026-12-08: en-zh lists `cmn_Hans` and requires `>>id<<`; tr-ar requires `>>ara<<` (noted in `docs/registration_payloads.md`). Tests cover the prefix, the vocab check, the CLI wiring and the fatal Traditional check. |
| H6 venv not tied to Python 3.12 | fixed | README, SUBMISSION, `docs/reproducibility.md`: first command `py -3.12 -m venv .venv`, every later command `.venv\Scripts\python` (one Linux/macOS comment line); same in CONTRIBUTING, TEAM_TASKS Phase 4 and the PR template. The README GPU block no longer installs unpinned packages: `-r requirements\gpu.txt` then `--no-deps -e .`. (Default `python`/`py` on this machine is 3.14.) |
| H7 GPU torch never specified | fixed / **blocked** | Phase 3 machine stated (RTX 5070 Ti; T4 is the fallback with its preinstalled torch). `requirements/gpu.txt` pins `torch==2.14.1+cu130`, the TURAS-proven build; resolves with the full pins on 3.12/Windows. **Deviation:** the review asked for the cu128 index, but cu128 has no torch 2.14 wheel (newest cp312 win_amd64: 2.11.0), so the proven cu130 build is pinned; `BLOCKED.md` item 9 (install + `check_env --device cuda` on the 5070 Ti; Raouf picks cu128 2.11.0 instead if required). `cuda_device_problem` (`env.py`) checks `is_available()` and that `torch.cuda.get_arch_list()` holds a build that runs on the GPU under CUDA binary compatibility: `sm_XY` runs on X.z for z ≥ Y, `compute_XY` PTX on any GPU ≥ X.Y. So an sm_89 GPU such as an L4 passes on a wheel built for sm_80/86; an exact match was required before the branch review; `_resolve_device` stops instead of falling back to CPU and `check_env.py --device cuda` exits 2. Tests use a fake torch (none installed here). |
| Pins (review 'requirements pins') | fixed | Applied `datasets==5.0.1`, `numpy==1.26.4`, `protobuf==4.25.9`, `pytorch-lightning==2.6.6` (`anthropic>=2.18,<3` in K2; the rest were already pinned). **New finding:** the scaffold's `requirements.txt` was unsatisfiable (`uv pip compile`: unbabel-comet 2.2.7 needs numpy < 2, scipy 1.18.1 needs numpy ≥ 2); CI never installs it. `scipy` → 1.17.1 and `pandas` → 3.0.6 (newest numpy-1.26-compatible), mirrored in `requirements/dev.txt`. Resolved: full set on 3.12/Windows; dev set on 3.11/3.12 × Linux/Windows; fresh 3.11 and 3.12 venvs from `dev.txt` pass `pytest -q`. |
| M1 retired `claude-sonnet-4-5` offered | fixed | Removed from `configs/judges.yaml`; listed as do-not-use in `docs/decisions.md`. |
| M2 `gemini-2.5-flash-lite` | fixed | `gemini-3.5-flash-lite` (fallback `gemini-3.1-flash-lite`), no hard-coded default in `LiveGeminiJudge`, schema-constrained JSON, no temperature (ignored on 3.x). |
| M3 NIM slug/RPM stated as fact | fixed | `slug_status: unverified` + `slug_verified_on`; `05_run_judges.py` refuses live runs until verified; RPM note marked unofficial; `max_retries=6`. Slug choice is **blocked** on the team key. |
| M6 leakage audit compares nothing defined | fixed | `sha256_text` and the n-gram audit use NFC text. New `audit_all_pairs` (`leakage.py`), called by `prepare_all`: dev ∩ devtest and diagnostics (primary + reverse) ∩ (dev ∪ devtest); there is no tuning set (beam=4 fixed a priori), recorded as `tuning_set`. **New finding:** the committed `data/leakage_audit.json` claimed `ZERO_OVERLAP_VERIFIED` with `train_or_val: 0` (it compared no FLORES+ text); it now says `PENDING` (see L12). Tests: NFC hash, a diagnostic near-duplicate of a devtest sentence caught by n-gram, `prepare_all` end to end on synthetic FLORES rows. |
| M7 no stratum, no seed | fixed | `STRATIFY_SEED = 20261214` (was 42) in `flores.py`, the `01_prepare_flores.py` default and `flores_zh_tr.json`. Strata: FLORES+ `domain` × source-length tercile, cut on the devtest lengths (`length_tercile_cuts`; were fixed 30/65-character cuts), proportional largest-remainder allocation. Seed, cuts and per-stratum counts go into `split_manifest.json`; ids were already stored (K1). No sample had been drawn yet. |
| M11 `datasets` unpinned, `open_subtitles` script-only | fixed | `datasets==5.0.1` (Pins). OpenSubtitles recorded as dropped and checked through the OPUS API only: the misnamed `open_subtitles_hf_zh_tr_available` became `open_subtitles_zh_tr_in_opus_api`, and an API error now records `null` (unknown) with a warning instead of `false`. |
| M13 11 seed sentences make 300 impossible | fixed | `diag_11` keeps one sentence (医生…她…). The second moved to the reverse file as `rev_04` (`seed-from-research-report`), replacing a drafted item, which is recorded in `decisions.md`. Counts stay 50 + 10. |
| L12 verifier cannot pass the scaffold and fail a bad repo | fixed | `verify_submission.py --stage scaffold\|final`. The default `scaffold` accepts a `PENDING` audit. `final` needs all of:
- a `ZERO_OVERLAP_VERIFIED` audit at version 1.1, with nonzero counts for dev, devtest and both diagnostic sets;
- `data/splits/split_manifest.json`;
- a `results/handoff_manifest.json` that lists at least one file, each matching its SHA-256.

Any stage rejects a `ZERO_OVERLAP_VERIFIED` certificate that compared nothing. Before the branch review a hollow repo passed `final`. Today `--stage final` exits 2 with one `VERIFY FAILED` line. |
| L5 verifier 'recomputes scores' | partial | Already correct: the verifier is stdlib-only and never recomputed scores. Changed: the false claim in `scripts/README.md`. Recomputing scores means re-running `04_eval_metrics.py`; no separate `--verify` flag was added. |
| L9 reverse-file field names | partial | Keys not renamed (see deviations); the swapped roles are documented in `docs/contracts/data.md` and `data/README.md`. |
| M12 METEOR 'Turkish partially supported' | fixed | Reproduced: the old `compute_meteor` raised `LookupError: Resource 'wordnet' not found` offline (NLTK 3.10.4 defaults: English Porter stemmer + English WordNet). Now exact-match only (identity stemmer, empty synonym source), caveat says so; `metrics.json` (`mode`), README, `evaluation.md`, PROTOCOL §5 updated. Test: stem variants and synonyms score like unrelated words; skips without `nltk`. |
| M10 Python rule contradicts itself | fixed | `require_scoring_python()` (`metrics.py`): `04_eval_metrics.py` exits 2 on any Python but 3.12; `metrics.json` gains `scoring_python: 3.12`; `pyproject.toml` keeps `>=3.11,<3.13` for CI 3.11 unit tests. Tests: unit, and `main()` under a patched 3.11 `version_info` writes nothing. |
| L14 COMET CI method unspecified | fixed | `04_eval_metrics.py` runs the same paired bootstrap (segment scores, `--paired-bs-n`) for COMETKiwi and COMET-da as for chrF++; method recorded in `metrics.json` `bootstrap.method`, README, `evaluation.md`, PROTOCOL. **New finding (fixed):** the paired bootstrap paired by position, so two systems scored on different devtest items of equal count were compared silently; it now stops (exit 2). Two prediction files that name the same system also stop the run; before, the second silently replaced the first in the bootstrap. Tests:
- COMET keys in `bootstrap_ci.json` (fake COMET);
- mismatched ids refused;
- duplicate systems refused;
- reversed file order gives the same bootstrap. Mutation-checked: removing the id sort makes this test fail. |
| L1 COMET 'zh→tr not in training' | fixed | Marked unverified (neither card lists training pairs) and extended to COMETKiwi in `compute_comet`, `metrics.json`, README, `evaluation.md`. Not checked against Rei et al. 2022. |
| L3 '80.91' figure without input | fixed | Dropped from README and `evaluation.md` (no input sentence recorded); the reproduced 13a 0.00 vs zh 100.0 claim stays. |
| M5 OPUS-MT scores mix test sets | partial | Already correct: most card scores named their test set, and nothing claimed a FLORES score for `opus-mt-zh-en`. Changed: `en-zh` now names Tatoeba-test.eng.zho (README, `models.yaml`, `registration_payloads.md`); README and `models.yaml` note that card chrF is 0–1 and card scores are never comparable or tabulated. |
| L4 missing licence texts | fixed | Added `licenses/Apache-2.0.txt`, a byte copy of a local package's licence whose SHA-256 matches the canonical apache.org file (its appendix keeps the `[yyyy] [name of copyright owner]` placeholder). With Raouf's OK (2026-12-09), added `licenses/CC-BY-4.0.txt` and `licenses/CC-BY-NC-SA-4.0.txt`, byte-for-byte copies of `https://creativecommons.org/licenses/by/4.0/legalcode.txt` (SHA-256 `9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411`) and `https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.txt` (SHA-256 `e66c269d4819aaab34b49ef5220c4ddab6756f21bb5180761a4eb8561f2b7bbd`). CC 4.0 legal code has no fill-in appendix, so the check is: unmodified bytes, all 8 sections, no names inserted, same layout as the CC texts already in `licenses/`. `licenses/README.md` and the README `licenses/` row now list all six texts. |
| L10 seeds needing the native check | fixed | Queue (diag_26 对牛弹琴, diag_06 老教授, diag_16 听说, diag_31 块/表) recorded in `data/README.md`; not adjudicated. |
| L11 Phase 1 HF gate covers judge IDs | fixed | `TEAM_TASKS.md` Phase 1: HF IDs verified for `models.yaml` only; judge IDs against provider list endpoints (README judge row already said so). |
| M8 human labels can't calibrate the judges | partial | Already in place from K3/H4: `05_run_judges.py` refuses a full live run until ≥ 50 human labels match their SHA-256 lock (`MIN_HUMAN_LABELS`), human-vs-LLM κ carries a 95% CI and a construct note (human = hop-2 EN→TR adequacy + TR fluency; LLM = zh-source adequacy), README names the 20–30-item outside native check. Changed: `TEAM_TASKS.md` Phase 5 states the dimension and that labels are locked **before** the full Phase 4 judge run (Phase 5 had listed them after Phase 4). |
| M9 git | partial | Already correct: this clone has the repo-local identity `afel6` + noreply email. Changed: `CONTRIBUTING.md` §1 no longer claims the scaffold is the only direct commit (main has three: `8df99f3`, `6619881`, `b8f195d`, already on `origin`) and documents the identity step. Rewriting main to move those commits into a PR would need a force-push: not done; Raouf's call. |
| H2 judge prompts never given | n/a | The built `configs/judges.yaml` holds the Round 1–3 prompt texts verbatim (`prompts:`). |
| L2 PoLL evidence is QA, not MT | n/a | The repo cites PoLL only as design ("PoLL-inspired"); no κ or cost figure is offered as evidence for MT. |
| L6 `33.8` grep is a regex | n/a | No such grep exists in the repo (prompt-only). |
| L7 "match conventions exactly" | n/a | No such claim in the repo; CONTRIBUTING's written rules are the spec. |
| L8 student IDs in contribution file names | n/a | All six files in `contributions/` already carry student IDs. |
| L15 PR template location | n/a | It is at `.github/pull_request_template.md`, where GitHub reads it. |
| L13 unprovable LoRA negative | fixed | `decisions.md` rationale rests on time alone; the claim became "not found in our search". Also noted there: `opus-mt-tc-bible-big-mul-mul` (cmn → tur, `>>tur<<`) as an optional direct OPUS baseline, not added. |

## Antigravity-owned files edited (minimal, line-level)

| File | Why |
|---|---|
| `README.md` | Judge row (K2/M2/M3/L11), now with Gemini on team diagnostics only and the 2-judge FLORES+ rule (Raouf's decision 1); HF login comment names the data owners, never an agent, never Raouf (K3, Raouf's decision 2); English-original confound bullet in Honest Limitations (H3); HF-verification sentence scoped and `flores200` claim removed (H1/M4); setup blocks use `py -3.12` + `.venv\Scripts\python` and `requirements\gpu.txt`, Phase 3 machine stated (H6/H7); dataset-table cells for the leakage audit and the stratification seed (M6/M7); metric rows, OPUS card-score note, licences row and two limitation bullets (M5/M10/M12/L1/L3/L4/L14). |
| `scripts/check_env.py` | `--device cpu\|cuda`; with `cuda`, exits 2 when torch cannot run on the GPU (H7). |
| `scripts/verify_submission.py` | Docstring items 5–6 state the final-stage requirements. `--stage scaffold\|final`. `check_leakage_and_splits(stage)` checks the certificate; at `final` it also needs a 1.1 audit with all four counts nonzero and `split_manifest.json`. `check_handoff_manifest(stage)` needs a non-empty handoff manifest at `final`. Docstring items 5–6 updated (M6/L12, branch review). Still stdlib-only. |
| `docs/registration_payloads.md` | Option 2's council line also says Gemini sees team diagnostics only. `>>ara<<` token note on the tr-ar backup line (H5); `en-zh` card score names its test set (M5). The council line had stale judges (`claude-haiku-4-5-20251001`, `gemini-2.5-flash-lite`); it now names the current judges, with Gemini on team diagnostics only (M2, Raouf's decision 1). If this payload was already submitted, the registered copy predates the decision. |
| `tests/test_judging.py` | Three added κ tests (headline vs diagnostic stratum, human-vs-LLM CI, CI formula); existing tests unchanged (H4). |
| `BLOCKERS.md` | The HF bullet now says the step is not Raouf's: Almutesim (FLORES+) and Abdullah (COMETKiwi) log in on their own accounts, with a pointer to `BLOCKED.md` items 4 and 10 (K3, Raouf's decision 2). |

## Deviations from the fix instructions

- Translation rows keep the existing field name `hypothesis` (the review's `hyp` was shorthand); `source` is removed.
- "Headline metrics and κ use the 250 devtest items only": κ and council verdicts use the 250 devtest items of `test_300`; automatic metrics use whatever devtest items the prediction file holds (the 250, or the full 1,012 the protocol already scores), always without diagnostics.
- L9 asked for `source_tr` / `reference_zh` in the reverse file. Renaming would need a second schema and loader branch for 10 rows, so the keys stay and their roles are documented.
- Raouf's decision 1 changes the council on FLORES+ items from 3 judges to 2 (NIM + Claude). PROTOCOL v1.1 §6/§7 records it; with two judges a split is `REVIEW` rather than a forced majority.

## Branch review (independent code-reviewer, before the final commit)

0 CRITICAL, 0 HIGH. Each finding was checked against the code before fixing, and the tests came first.

| Finding | Status | Change |
|---|---|---|
| MEDIUM: `--stage final` passed a hollow repo (empty handoff manifest, no split manifest, only dev counted) | fixed | `final` stage requirements: see L12 above. Tests: 8 certificate cases and 4 handoff cases. |
| MEDIUM: no test caught pairing by position | fixed | Reversed-file-order test; mutation-checked (it fails without the id sort). |
| LOW: exact `sm_XY` match blocks sm_89 GPUs (Colab L4) | fixed | CUDA binary-compatibility rule (H7 row); 5 parametrized cases. |
| LOW: duplicate system names overwrite each other | fixed | `04_eval_metrics.py` exits 2 (L14 row). |
| LOW: `export KEY=value` lines ignored by `load_env_file` | fixed | A leading `export ` is stripped; test. |
| LOW: the Python 3.12 tests never run in CI | refuted | `.github/workflows/packaging.yml` runs a 3.11 + 3.12 matrix. |

A second review covered the commits for Raouf's decisions: 0 CRITICAL, 0 HIGH, verdict APPROVE.

| Finding (second review, plus advisor) | Status | Change |
|---|---|---|
| MEDIUM: the Gemini guard failed open for a client without `flores_allowed` | fixed | Default is now deny; NIM and Claude opt in, and `JudgeClient` declares the field. Test with a bare client, mutation-checked. |
| MEDIUM: kappa paired judges' votes by position | fixed | Stops when judges in one stratum hold different items. Test. |
| Advisor: only `source_zh` was matched, but Round 3 sends `reference_tr` | fixed | The (source, reference) pair must match `data/diagnostics/`. Test: a team source with a foreign reference is refused. |
| Advisor: `--stage final` was tested only on hand-written fixtures | fixed | The fake-FLORES `prepare_all` end-to-end test now runs `check_leakage_and_splits("final")` on the real outputs, and it passes. |
| Advisor: stale "3-judge" wording | fixed | README (story, TBD header, Honest Limitations bullet on the two-judge headline council), PROTOCOL §6 panel, `configs/README`, `scripts/README`, slide outline (slides 6 and 11), speaker script, `six_contrast_cases.md`, both registration payloads, `council.py` docstrings. Left alone: Mohamed's contribution record (his file; it still lists old model IDs) and the dated `decisions.md` N=300 rationale. |
| LOW: `sm_90a`-style builds are not matched; a tab after the shell keyword in env lines is not handled | not changed | Rare; noted. |

## Verification (2026-12-09, final state of the branch)

| Check | Result |
|---|---|
| `pytest -q`, project `.venv` (Python 3.12, full pins) | 102 passed |
| `pytest`, CI-like venv from `requirements/dev.txt`, Python 3.11.15 | 90 passed, 12 skipped (3.12-only scoring pin; nltk, anthropic, google-genai not in dev.txt) |
| Same, Python 3.12.13 | 96 passed, 6 skipped (nltk, anthropic, google-genai not in dev.txt) |
| `python scripts/verify_submission.py` (scaffold) | exit 0: `CH2TR verify_submission OK (no results yet (scaffold verified))` |
| `python scripts/verify_submission.py --stage final` | exit 2: `VERIFY FAILED: --stage final needs a ZERO_OVERLAP_VERIFIED audit …, found 'PENDING'` (expected until FLORES+ is prepared) |
| Mock council, 5 FLORES-like + 3 diagnostic items | `mock_gemini` judged the 3 diagnostics, 5 withheld; `06_compute_kappa.py`: headline judges claude + nim, diagnostics stratum all three |
| Control-character scan of tracked text files | clean (107 files) |
| Licence texts (L4) | SHA-256 of `licenses/CC-BY-4.0.txt` and `licenses/CC-BY-NC-SA-4.0.txt` equal the creativecommons.org downloads |

Not run here: anything that needs a token, a gated download, an API key or a GPU (`BLOCKED.md`).

## Still blocked (owner in `BLOCKED.md`)

Item 1 (Gemini) is decided. Open:
- 2: NIM slug (Raouf)
- 3: NIM data use (Raouf)
- 4a: FLORES+ login (Almutesim)
- 4b: COMETKiwi login (Abdullah)
- 5: API keys (Raouf)
- 6: human labels (Raouf)
- 7: native check (Raouf)
- 8: drafting model (Raouf)
- 9: 5070 Ti GPU setup (Raouf)
- 10: where the gated steps run (team)

Also pending: the M9 history rewrite (force-push; Raouf's call). L4 is closed: the CC-BY-4.0 and CC-BY-NC-SA-4.0 texts were added with Raouf's OK.
