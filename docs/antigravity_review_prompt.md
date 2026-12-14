# Independent review of CH2TR with Google Antigravity

**Status: not run.** The independent Antigravity review has not been run yet.
Antigravity on Raouf's laptop is the desktop app, which needs a person at the
keyboard, so a human has to start the session with the steps below.

Written on 2026-12-14 against `main` at `3e23b54`. Review the `main` that is
current on the day you run it, and record its SHA in the review.

## 1. Setup (human, before the agent starts)

The existing CH2TR checkout holds gitignored FLORES+ files. Clone into a new,
empty folder and open only that folder in Antigravity; leave the existing
checkout closed. Run in PowerShell:

```powershell
# A new folder named after the current time, so it starts empty
$Root = Join-Path $HOME ("ch2tr-antigravity-review-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
New-Item -ItemType Directory -Path $Root
Set-Location $Root
git clone https://github.com/afel6/CH2TR
Set-Location CH2TR
Get-Location   # note this path: section 4 starts here

# Both lines must print False, and git ls-files must print nothing
Test-Path data\raw, outputs\judgments
git ls-files data/raw outputs/judgments

# Note the main SHA, create the review branch, keep the second venv out of git
git rev-parse --short HEAD
git switch -c antigravity/review-2026-12-14
Add-Content .git\info\exclude ".venv311/"

# Both versions must print; if 3.11 is missing:
#   winget install --id Python.Python.3.11 --exact
py -3.11 --version
py -3.12 --version
```

If a check prints anything else, stop here.

Then, in Antigravity:

1. Open the folder that `Get-Location` printed as the workspace, and no
   folder above it.
2. Sign in on the free individual plan. Add no API key, billing account or
   Google Cloud project.
3. Keep **Settings > General > Global Permissions > Permission Preset** on
   **Request Review** (the default), so every terminal command waits for you.
   Approve a command only when the HARD RULES block of the prompt allows it.
   (Menu names as in the Antigravity documentation on 2026-12-14.)
4. Paste the prompt from section 2. If `docs/antigravity_review_prompt.md` is
   missing from the clone, paste section 3 straight after it.

The rules rest on two sources: the team decision of 2026-12-08 that FLORES+
text never goes to Gemini, on any tier (`docs/decisions.md`, `BLOCKED.md`),
and the FLORES+ gated terms (`NOTICE`).

## 2. The prompt

```text
You are an independent grader and fixer for CH2TR, a Chinese-to-Turkish
machine translation project comparing direct translation with an English
pivot. The workspace is a fresh clone on branch antigravity/review-2026-12-14.
Grade the repository, fix small faults in separate commits, and write
ANTIGRAVITY_REVIEW.md. Raouf, a team member, reviews your branch before
anything merges.

HARD RULES (they hold for the whole session)
1. FLORES+ text never reaches you or Gemini, on any tier (team decision
   2026-12-08 in docs/decisions.md; FLORES+ gated terms in NOTICE). Its source
   and reference text lives only in data/raw/ and outputs/judgments/, which
   are gitignored and absent here. Download nothing from Hugging Face. When a
   test flags a file, quote its name and the hash the test prints, never text.
2. Free tier only: add no API key, token or .env file, and log in to no
   service.
3. Commands you may run: git status, log, diff, show, grep, ls-files,
   rev-parse, add <path>, commit, revert; the venv, pip, verify and pytest
   lines of step 2; scripts/check_env.py with no flags, run with the venv
   Python. Every other script stays unrun, in particular:
   scripts/01_prepare_flores.py downloads
   FLORES+; scripts/02_run_nllb.py and scripts/03_run_opus_pivot.py rewrite
   outputs/translations/, whose files are hashed in
   results/handoff_manifest.json; scripts/04_eval_metrics.py needs FLORES+
   references; scripts/05_run_judges.py and
   scripts/run_nim_judge_and_kappa.py call judge APIs.
4. Commit only on antigravity/review-2026-12-14, staging each file by path.
   Pushing, merging, rebasing and force operations are Raouf's: run no
   git push, merge, rebase, reset --hard or checkout of main.
5. Hashed files stay byte for byte: results/handoff_manifest.json, every
   path it lists, evals/human_blind_labels.jsonl and
   results/human_blind_labels.sha256. A wrong number is a finding, not an
   edit.

STEPS (finish each before the next)
1. Orient. Run git rev-parse --short origin/main and git status. Read
   README.md's grader section ("For graders"; at 3e23b54 it is "Quick
   Verification (Fresh Clone)"), then SUBMISSION.md, results/README.md and
   results/final/report.md. Done when you can state the headline claim and
   the committed file behind each headline number.
2. Install and test on Python 3.12, then 3.11, in PowerShell:
     py -3.12 -m venv .venv
     .venv\Scripts\python -m pip install --upgrade pip
     .venv\Scripts\python -m pip install -r requirements/dev.txt
     .venv\Scripts\python -m pip install --no-deps -e .
     .venv\Scripts\python scripts/verify_submission.py --stage final
     .venv\Scripts\python -m pytest -q
   For 3.11 run the same lines with py -3.11 and .venv311 in place of
   .venv. Done when you hold, for both versions, every exit code, the
   pytest passed/failed/skipped totals and the last 15 lines of each verify
   and pytest run. A failure is a finding: diagnose it before any fix.
3. Grade each criterion out of 5:
   - Data Novelty: data the project adds (team-written diagnostics, human
     labels, the NTREX-128 second test set) against reused benchmarks.
   - Problem Novelty: how new the question (direct zh->tr against an English
     pivot) is, and how sharply it is framed.
   - Rigor: choices fixed in advance (beam 4, seeds, bootstrap), statistics,
     human-evaluation design, stated limits.
   - Correctness: install and tests pass, numbers trace to committed files,
     claims match the evidence.
   Every point lost carries one piece of evidence as file:line.
4. Audit every row of the checklist table in docs/antigravity_review_prompt.md
   (section 3; if that file is absent, the table follows this prompt). Done
   when every row has a verdict (pass, fail or unresolved) and evidence: a
   file:line, a command with its output, or a number.
5. Fix small faults: a broken link or anchor, a stale sentence, a typo, a
   comment that misdescribes its code, a doc and test mismatch of about 20
   lines or fewer. One fault per commit, with a conventional-commit message
   (docs: ..., fix: ..., test: ...). After each commit rerun the 3.12 verify
   and pytest lines; if either fails, git revert that commit and list the
   fault for Raouf. Three attempts per fault at most. Larger changes, any
   number in README.md or results/, and any change to method, scope or
   claims go on the list for Raouf.
6. Write ANTIGRAVITY_REVIEW.md at the repository root with these sections:
   Commit reviewed (the origin/main SHA); Grade (criterion, score /5,
   evidence per point lost, total /20); Findings (severity, file:line,
   checklist row, what is wrong); Fixes made (commit SHA, message, files);
   Test output (exit codes, totals and last lines for 3.11 and 3.12);
   Needs a human decision. Commit it as "docs: add Antigravity review", then
   rerun the 3.12 verify and pytest lines.
7. Stop. Print git log --oneline origin/main..HEAD and the "Needs a human
   decision" list, then wait for Raouf.
```

## 3. Checklist

| Check | Where to look | Pass when |
|---|---|---|
| Install promise vs `requires-python` | `pyproject.toml` (`requires-python = ">=3.11,<3.13"`), README.md grader section, SUBMISSION.md "Fresh-Clone Verification", `requirements/dev.txt` | README, SUBMISSION and pyproject allow the same versions (3.11 and 3.12), give the same reason (`numpy==1.26.4` for `unbabel-comet==2.2.7`), and the install completes on both |
| Fresh-clone quickstart | README.md Windows block, SUBMISSION.md | Every command, in the order given, exits 0 on 3.12 and 3.11; pytest reports 0 failed; each skip matches README's note on absent optional packages |
| CI matrix | `.github/workflows/packaging.yml`, `.github/workflows/adaptation.yml` | Packaging runs ubuntu-latest and windows-latest on 3.11 and 3.12 with the README's commands (verify, install, `pytest -q`); CPU Smoke runs on 3.12; the latest run on `main` is green on the repository's Actions page |
| Numbers vs `results/` | README.md and SUBMISSION.md tables; `results/final/report.md` (it names the source of every number); metric CSVs and bootstrap JSONs under `outputs/translations/`; `results/comet_meteor/`, `results/ntrex128/`, `results/kappa_report.json`, `results/kappa_rounds_partial.json`, `results/human_blind_reconstruction.json` | Every number in README.md and SUBMISSION.md equals a committed file at the stated rounding; each mismatch is listed with both values and both paths |
| κ reporting honesty | README.md, SUBMISSION.md, `results/final/report.md`, `docs/judging.md`, `results/kappa_report.json`, `results/kappa_rounds_partial.json`, `results/judge_run_status_2026-12-13.md`, presentation files | Every κ and judge-run status equals a committed results file and states its scope. At `3e23b54`: only NIM ran live (Claude and Gemini were not run) and it finished all three rounds after the deadline, so the pre-registered council Fleiss' κ cannot be computed (`council_fleiss_kappa` is `null` in `results/kappa_report.json`); the human-vs-LLM κ on the judge's final (council-decision) label is 0.275 (file value 0.2749, 95% CI 0.1033 to 0.4465, n = 60, warning band) in `results/kappa_report.json`, and per round 0.3668, 0.3394 and 0.328 in `results/kappa_rounds_partial.json`; each is called a post-deadline addendum and not the pre-registered statistic. A κ added later needs its own committed file and the same labelling. The human labels are described as one annotator, a team member, who read the Turkish only; the diagnostics stratum (`"reported": false` in `results/kappa_rounds_partial.json`; `diagnostics_stratum` in `results/kappa_report.json`) is in no headline; no line still calls the live judge run pending |
| Baselines fairness | `docs/decisions.md` (beam 4 fixed a priori), `configs/decoding/presets.json`, `configs/models.yaml`, `configs/evaluation/metrics.json` (`paired_bs_n`, `seed`), `configs/datasets/flores_zh_tr.json` (`seed`), `src/ch2tr/evaluation/metrics.py`, `src/ch2tr/data/flores.py` | Every headline system uses beam 4 on the same test set; the beam sweep is an ablation and picks no headline; the paired bootstrap uses 3000 resamples with seed 42; `test_300` is drawn with seed 20261214; code defaults, configs and docs agree |
| FLORES+ handling | `.gitignore` (`data/raw/`, `outputs/judgments/`), `tests/test_no_flores_text_committed.py`, `tests/test_gemini_flores_guard.py`, NOTICE, `evals/README.md` (free-text notes withheld) | Both tests pass; `git ls-files data/raw outputs/judgments` prints nothing; the docs say FLORES+ text is not redistributed. The leak test scans outputs, results, figures, contributions and presentation only: list the `src/` and `tests/` files holding Chinese strings for Raouf to confirm they are team-written, quoting no text |
| Licences | `LICENSE`, `NOTICE`, `licenses/README.md`, `licenses/*.txt` | Every dataset and model the README names has a NOTICE entry; FLORES+ and NTREX-128 are CC BY-SA 4.0 wherever they are named; each licence named has its text in `licenses/` |
| `contributions/` | `contributions/README.md`, the six member files | One record per team member, named `<Name>_<student-id>_<github-login>.md`; every row cites a PR, commit or path that resolves (`git show --stat <sha>`, `git ls-files <path>`) |
| Presentation files | `presentation/README.md`, `CH2TR_Presentation.pptx`, `SPEAKER_SCRIPT.md`, `SLIDE_OUTLINE.md` | The files presentation/README.md lists exist; numbers and κ wording in the script and outline match README.md and the κ row; a deck you cannot open is marked unresolved |
| Docs links, stale claims, comments | README.md, SUBMISSION.md, `docs/`, `results/README.md`, `scripts/README.md`, `BLOCKED.md`, `TEAM_TASKS.md`, comments in `src/` and `scripts/` | Every relative link and `#anchor` resolves; no sentence contradicts a committed file; each comment says what its code does |

## 4. Reviewing the result (Raouf)

In the clone folder that section 1 printed:

```powershell
git fetch origin
git log --oneline origin/main..antigravity/review-2026-12-14
git diff --stat origin/main...antigravity/review-2026-12-14
git diff origin/main...antigravity/review-2026-12-14
.venv\Scripts\python scripts/verify_submission.py --stage final
.venv\Scripts\python -m pytest -q
```

Read `ANTIGRAVITY_REVIEW.md` and every commit. Drop a commit you reject with
`git revert <sha>`. Settle each "Needs a human decision" item yourself.
Only then publish the branch and open the pull request:

```powershell
git push -u origin antigravity/review-2026-12-14
gh pr create --base main --head antigravity/review-2026-12-14 --title "docs: independent Antigravity review" --body-file ANTIGRAVITY_REVIEW.md
gh pr checks --watch
```

Merge only when every check is green: Packaging on ubuntu and windows for
Python 3.11 and 3.12, and CPU Smoke.
