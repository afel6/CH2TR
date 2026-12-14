# Live Judge Run Runbook

The council run below was not executed. Single-judge NIM runs were made on 2026-12-13 (night), after the
human-label lock, with batched prompts because the NIM free tier answered about one call at a time. The
`v1-batch-terse` run finished all three rounds at 00:13:44 TST on 14 December, after the 23:00 deadline (a
post-deadline addendum), giving `results/kappa_report.json` (and the per-round `results/kappa_rounds_partial.json`,
`results/judge_run_status_2026-12-13.md`). They are recorded in `docs/decisions.md` (2026-12-13 night and 2026-12-14 entries) and `docs/open-items.md` ("Judge run
and κ: steps"). The locked pairs file `outputs/judgments/paired_test_300.jsonl` (the team Drive copy) holds the
candidates only; `scripts/run_nim_judge_and_kappa.py` joins it with the FLORES+ source file `data/raw/test_300.jsonl`
(supplied by Almutesim, checked row by row; `docs/open-items.md` item 3). A file built in step 2 below carries the
source text itself.

Owner of the run and of every credential: Raouf (`afel6`). Prepared by Mohamed (`mokamaleldin`), 2026-12-10. Every
command below exists in the repository with these arguments. Windows PowerShell from the repo root, like
`BLOCKED.md`. Nothing here sends a key anywhere except the provider SDK calls inside `05_run_judges.py`.

**Stop rule (CONTRIBUTING §7).** If a step fails, stop and record it in `BLOCKED.md`. Never paste a key into a
chat, a commit or a command line, and never start a paid call that is not recorded in `configs/judges.yaml`.

Sample sizes: the judge sample is **300 forward items** (250 frozen FLORES+ devtest items + 50 team diagnostics) and
optionally **10 reverse diagnostics**. The full FLORES+ devtest benchmark (1,012 items) and NTREX-128 (1,997 items) are
automatic-metric experiments; judge numbers never describe them.

## 0. Order of work (who does what)

| Step | Who | Needs |
|---|---|---|
| 1. Record the judged system pair, provider decisions and prompt choice in `configs/judges.yaml` | Raouf | `docs/open-items.md` items 2, 3, 11, 13, 15 |
| 2. Build the judge input `outputs/judgments/paired_test_300.jsonl` | Whoever builds the blind sheet (Mohamed, PR #8), **not** the annotator | Omar's prediction files + run manifests; the authorized `data/raw/test_300.jsonl` handoff (Almutesim) |
| 3. Blind sheet → annotation → export → lock (PR #8) | Mohamed (build-key, export), Raşit (annotate, check) | Step 2 |
| 4. Rebuild the same judge input on the machine that runs the judges and compare its SHA-256 | Raouf | Step 3 committed |
| 5. Readiness, live 10-item dry run, full run, report | Raouf | Everything above |

Raşit Isaoglu (`Rxd3`; linguistics lead and native Turkish speaker, a team member rather than an independent
annotator) annotates blind, so he must not hold the paired file (it shows which candidate is direct) before his
labels are exported and locked (`BLOCKED.md` item 6, PR #8).

## 1. Environment (the machine that runs the judges)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements\dev.txt -r requirements\judges.txt   # judges need no GPU
.venv\Scripts\python -m pip install --no-deps -e .
.venv\Scripts\python -m pytest -q                                 # expect all passed (1 nltk skip is fine)
```

Keys go only into the local, git-ignored `.env`: `NVIDIA_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` (and
`TYPESAFE_API_KEY`, the TypeSafe AI key, only if Jev is enabled with a recorded contract).

## 2. Record the decisions (`configs/judges.yaml`)

| Key | Value |
|---|---|
| `judge_pair.zh-tr.direct` / `.pivot` / `.num_beams` / `.decision` | the approved pair, e.g. two system keys from protocol §2, `4`, `"<pair>, Raouf, <YYYY-MM-DD>"` |
| `judges.nim_judge.model`, `slug_status: verified`, `slug_verified_on` | a live, non-deprecated NIM model from the team key's model list (`docs/open-items.md` item 2) |
| `judges.nim_judge.data_use_decision`, `access_tier` | `"<decision>, Raouf, <YYYY-MM-DD>"`, one of `paid` / `trial_terms_reviewed` / `institutional` |
| `judges.claude_judge.data_use_decision`, `access_tier`, `access_arrangement` | as above, plus who pays and which key |
| `prompt_v2_approval` **or** `prompt_version: v1` | `"<approved>, Raouf, <YYYY-MM-DD>"` |
| `calibration.professor_approval` (optional) | only if the professor accepts hop-2 + Turkish fluency as calibration |

## 3. Build the judge input (step 2 and step 4)

Run manifests are Omar's `run-manifest.json` files of the two approved systems: the devtest run and the
`diagnostics_primary_50` run of each, at the recorded beam size. Replace `<direct>` / `<pivot>` with the system
keys and `<devtest run dir>` with the real run folder names.

```powershell
.venv\Scripts\python scripts\build_judge_pairs.py `
  --direct-manifests "outputs\translations\<direct>\<devtest run dir>\run-manifest.json" "outputs\translations\<direct>\diagnostics_primary_50\beam4\run-manifest.json" `
  --pivot-manifests  "outputs\translations\<pivot>\<devtest run dir>\run-manifest.json"  "outputs\translations\<pivot>\diagnostics_primary_50\beam4\run-manifest.json"
```

It prints `Judge input OK: 300 items {'devtest': 250, 'diagnostics': 50} ...` and writes
`outputs\judgments\paired_test_300.jsonl` plus the text-free `paired_test_300.pairs.json`. It refuses any other
system, mock or unfinished runs, a beam mismatch, changed prediction files, missing or extra ids, and sources that
do not match the committed `data\splits\test_300.ids.jsonl` hashes. Its rows carry the source and reference text,
so the sidecar's `output_sha256` can never equal the locked `inputs.paired_sha256` in
`results\human_blind_reconstruction.json`: that lock applies to the candidates-only pairs file (fields `id`,
`direct_tr`, `pivot_tr`, `intermediate_en`, `direct_system`, `pivot_system`, `num_beams`). If you rebuild, pass `--output` with another git-ignored path under `outputs\judgments\` so the locked
file is not overwritten.

The current route starts from the locked pairs file and the FLORES+ source file:

```powershell
.venv\Scripts\python scripts\run_nim_judge_and_kappa.py --pairs outputs\judgments\paired_test_300.jsonl --sources data\raw\test_300.jsonl
```

It checks the pairs file's SHA-256 against `paired_sha256`, checks every source row against its `sha256_src` /
`sha256_ref` in `data\splits\test_300.ids.jsonl`, and joins the two by id into the git-ignored judge input
`outputs\judgments\judge_input_test_300.jsonl`.

Reverse (optional, after recording `judge_pair.tr-zh`):
`.venv\Scripts\python scripts\build_judge_pairs.py --direction tr-zh --direct-manifests <...> --pivot-manifests <...>`

## 4. Human labels (PR #8, merged 2026-12-13)

```powershell
# Mohamed (key holder), on his machine:
.venv\Scripts\python scripts\human_blind_labels.py build-key --paired outputs\judgments\paired_test_300.jsonl
# Raşit, after annotating his copy of the CSV:
.venv\Scripts\python scripts\human_blind_labels.py check --annotations <filled.csv> --received <as-sent.csv>
# Mohamed:
.venv\Scripts\python scripts\human_blind_labels.py export --annotations <filled.csv> --paired outputs\judgments\paired_test_300.jsonl
```

Done on 2026-12-13: the key file could not be found, so the labels and the lock were written by
`reconstruct` (exact text match against the hashed NLLB beam-4 predictions; `evals/README.md`) instead of `export`.

`export` writes `evals\human_blind_labels.jsonl` and `results\human_blind_labels.sha256`; both are committed before
any full judge run. The judge gate accepts **at least 50 and at most 100** locked labels (target 100) and the report
states completed, decided and REVIEW counts and the limitations.

## 5. Readiness check (no calls, no secrets printed)

```powershell
.venv\Scripts\python scripts\check_judge_readiness.py
```

Every required line must say `READY` and the last line `READY for the full live judge run` (exit 0). `BLOCKED`
names the owner, `MISSING` a file that is not on this machine, `INVALID` something to fix first. A key reported
"present" is not proof the provider works; the dry run is.

## 6. Live 10-item dry run (NIM only)

```powershell
.venv\Scripts\python scripts\05_run_judges.py --dry-run --input outputs\judgments\paired_test_300.jsonl
```

Check the printed counts and that `outputs\judgments\run_<UTC>\run_manifest.json` says `"status": "complete"`. A dry
run is not a result and is never reported.

## 7. Full judge run

```powershell
.venv\Scripts\python scripts\05_run_judges.py --input outputs\judgments\paired_test_300.jsonl `
  --candidate-manifests "outputs\translations\<direct>\diagnostics_primary_50\beam4\run-manifest.json" "outputs\translations\<pivot>\diagnostics_primary_50\beam4\run-manifest.json"
```

NIM and Claude judge all 300 items; Gemini judges the 50 team diagnostics only (FLORES+ never reaches Gemini). The
run refuses to start without the locked labels, and stores their hash in the run manifest.

## 8. Resume after an outage or a stop

A failed call is retried (`council.max_attempts`); if every attempt fails the run stops with exit 2, a failure code
(never provider text) and `"status": "incomplete"`. Fix the cause, then repeat the **same** command with `--resume`:

```powershell
.venv\Scripts\python scripts\05_run_judges.py --resume outputs\judgments\run_<UTC> --input outputs\judgments\paired_test_300.jsonl `
  --candidate-manifests <same manifests as step 7>
```

Resume refuses if the input, config, prompts, judges, judge settings (all but `base_url`, so keep `CH2TR_NIM_MAX_TOKENS` and `CH2TR_NIM_EXTRA_BODY` as they were) or mode changed. Never edit or delete files inside a run folder.

## 9. Statistics, review queue, safe export and figures

```powershell
.venv\Scripts\python scripts\06_compute_kappa.py --judgments-dir outputs\judgments\run_<UTC> --expected-ids data\splits\test_300.ids.jsonl
```

`--expected-ids` must list exactly the ids the run judged. The full 300-item run uses `data\splits\test_300.ids.jsonl`; the reported run judged only the 100 human-labelled items, so it needs the ids file of those items instead (`outputs\judgments\labelled_100.ids.jsonl`, local and git-ignored; see the docstring of `scripts/run_nim_judge_and_kappa.py`).

Writes `results\kappa_report.json` (swap-remapped Cohen's κ, pairwise κ, Fleiss' κ with CIs, confusion matrices,
REVIEW and conflict rates, human-vs-council κ, devtest headline and diagnostics stratum separately),
`results\review_queue.csv` (ids only), `results\judgments_safe\<run id>.json` (allow-listed fields, no text or
rationales) and `figures\judging\*.png`. It refuses partial runs, runs whose files changed, labels that differ from
the ones locked when the run started, and missing or extra items. Add
`--professor-approval "<approval>, <date>"` only if it was given.

Reverse run (optional): `05_run_judges.py --direction tr-zh --input outputs\judgments\paired_reverse.jsonl
--candidate-manifests <the two reverse diagnostics run manifests>` (Gemini needs them), then
`06_compute_kappa.py --judgments-dir outputs\judgments\run_<UTC>` (writes `results\kappa_report_tr-zh.json`).

## 10. Verify and publish safely

```powershell
.venv\Scripts\python scripts\verify_submission.py
.venv\Scripts\python scripts\check_judge_readiness.py      # the "no mock output under results/ or figures/" line must be READY
git status                                                  # outputs\judgments\ must not appear (git-ignored)
```

Commit only: `results\kappa_report*.json`, `results\review_queue*.csv`, `results\judgments_safe\`, `figures\judging*\`.
Never commit `outputs\judgments\` (raw rows, rationales, the paired file with FLORES+ text), `.env`, the blind key or
`private\`. The final-stage verifier (`verify_submission.py --stage final`) also needs `results\handoff_manifest.json`
(`SUBMISSION.md`).
