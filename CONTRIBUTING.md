# Contributing to CH2TR

CH2TR follows one repository workflow. Every contributor must follow these rules so commit history, attribution, and frozen evaluation artifacts remain auditable.

## 1. Branches & Pull Requests

- `main` is the default branch. Measured on 13 December 2026 (`git log --first-parent --no-merges origin/main` at `5ef4de7`), it holds 31 commits made directly on `main`, all by the lead, Raouf (`afel6`): the scaffold `8df99f3` (8 December 2026) and 30 later commits, the last `c509223` on 12 December 2026. The other members' work reached `main` through pull requests (16 merged by then).
- Before your first commit in a clone, set a repo-local identity (a shared laptop's global identity may be someone else's): `git config user.name <github-login>` and `git config user.email <id>+<github-login>@users.noreply.github.com`.
- All subsequent work goes through focused pull requests from feature branches named:
  ```
  feat/m<N>-<short-name>
  ```
  (for example: `feat/m2-flores-prep`, `feat/m3-nllb-pivot`, `feat/m4-comet-eval`).
- Every PR requires **at least one non-author technical approval** before merging. This rule was not enforced for this project's PRs: they were merged without a formal GitHub approval.
- **Merge as a merge commit** (no squash, no rebase) so individual member commits and GitHub attribution remain intact.
- **Never force-push another member's branch.**

## 2. Code Layout

- All core logic lives under `src/ch2tr/` (`data`, `translation`, `evaluation`, `judging`, `schemas`, `utils`).
- Files in `scripts/` are thin CLI wrappers that parse arguments and delegate to `src/ch2tr/` — **except** `scripts/verify_submission.py`, which is intentionally standalone and uses the Python standard library only.
- Adjustable settings (model IDs, decoding parameters, judge prompts, evaluation settings) live in `configs/`, never hard-coded inside scripts.

## 3. Frozen Artifacts

The following paths are marked byte-exact (`-text`) in `.gitattributes`:
- `configs/evaluation/**`
- `results/final/**`
- `data/splits/**`
- `data/leakage_audit.json`

Never alter a frozen release in place or edit hashes to conceal changes. Any protocol or split change requires a new dated entry in `docs/decisions.md` and a new versioned artifact.

## 4. Tests & Offline Discipline

- Add focused offline unit tests in `tests/` mirroring `src/ch2tr/`.
- Unit tests must **never** download models, fetch datasets, or call live external APIs.
- Tests that require optional GPU/API packages not installed in the lean dev environment must be cleanly skipped (`pytest.importorskip`), not failed.
- Run `.venv\Scripts\python -m pytest -q` and `.venv\Scripts\python scripts\verify_submission.py` before opening a PR (venv made with `py -3.12 -m venv .venv`).

## 5. Data, Secrets & Paths

- Never commit raw FLORES+ text (`data/raw/`), model weights (`*.pt`, `*.bin`, `*.safetensors`), full prediction dumps, caches, API keys, `.env` files, or local absolute paths.
- Only small reviewed manifests, split lists (`data/splits/*.ids.jsonl`: ids + hashes), leakage audits, diagnostic sets, and aggregate metric/kappa reports belong in Git. Prediction and judgment rows never carry FLORES+ source or reference text; judgments store a prompt SHA-256 only.
- README, slide and analysis examples quote source/reference text only from the team's own diagnostics (`diag_*`), never from FLORES+ (`tests/test_gemini_flores_guard.py` checks the docs).
- FLORES+ text never goes to Gemini, on any tier (Raouf, 2026-12-08; no billed Gemini). The Gemini judge sees team diagnostics only, enforced in `src/ch2tr/judging/council.py`. The same holds for AI coding tools: do not open `data/raw/` or `outputs/` (FLORES+ text) in a tool backed by a Gemini model (for example Antigravity). No check in the repository can enforce this.

## 6. Contribution Records

Each team member maintains their own file in `contributions/` named `<Name>_<student-id>_<github-login>.md`. Update your record in the PR that delivers your work. Do not credit work to a member solely because a file falls under their owned paths — credit only verified, merged deliverables.

## 7. Stop Rule for Gated, Secret or Paid Steps (automated tools included)

- If a step needs a token, gated-terms acceptance, an API key or paid API calls: **stop**, add it to the open items in `docs/open-items.md` (step, owner, what is needed, exact command for that owner; the stop rule is in `BLOCKED.md`), report, and wait.
- Never ask for, paste, print or store a token or key. API keys live only in Raouf's local, gitignored `.env`. Hugging Face gated terms and login (`hf auth login`) belong to the data owners on their own accounts: Almutesim (`Sam-Ali23`) for FLORES+, Abdullah (`abdu3061`) for COMETKiwi. Not Raouf, and never through an automated tool.
- Offline checks (`pytest -q`, `verify_submission.py`, `05_run_judges.py --dry-run --mock`) never need keys.
- A live check (model list, Hugging Face Hub, SDK signature, dataset card) that contradicts a fact recorded in the repo is also a stop: report it; do not work around it (`docs/decisions.md`, facts entry).
