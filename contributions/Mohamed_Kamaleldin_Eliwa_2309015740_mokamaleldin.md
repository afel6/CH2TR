# Contribution Record: Mohamed Kamaleldin Eliwa

- **Role:** Judge Engineer
- **Student ID:** 2309015740
- **GitHub Login:** `mokamaleldin`

## Owned Paths

- `src/ch2tr/judging/`, `src/ch2tr/schemas/`
- `scripts/05_run_judges.py`, `scripts/06_compute_kappa.py`
- `configs/judges.yaml`
- `results/kappa_report.json`

## Deliverables & Status

Work: PR #10 (`feat/mohamed-judge-engineering`, merged into `main` as `5fe72a0` on 13 Dec 2026; his six commits `599dce8`, `4ae54e7`, `60e2333`, `2089026`, `2012e83` and `ca7e753`, 10 Dec 2026), built on Raouf's PR #6 (`feat/judge-runner`), which was merged into main as `a570226` on 12 Dec 2026.

| Deliverable | Status | Evidence / PR |
|---|---|---|
| Stateless Rounds 1–3 council runner | Built on Raouf's PR #6 runner; extended with run manifests, row-level checkpoints, verified resume, tr→zh direction, safe failure codes | `src/ch2tr/judging/council.py`, `manifest.py`; tests `test_judge_security_resume.py` |
| Strict JSON validation & dry run | Implemented and tested (duplicate keys, truncation, refusals, fence policy, v2 closed code lists); `--dry-run --mock` passes offline | `parsing.py`, `schemas/validators.py`; `test_judge_parsing_prompts.py` |
| Chinese–Turkish judge prompts (v2, both directions, injection-safe) | Implemented and tested; proposed PROTOCOL v1.2; not approved, so no live run used them (`docs/open-items.md` item 13) | `prompts.py`, `docs/judging.md` §3 |
| Dataset protection and provider authorization (fail closed) | Implemented and tested | `provenance.py`, `council.items_for_judge`, `live_authorization_blockers` |
| Swap-remapped Cohen's κ, pairwise κ, Fleiss' κ, CIs, rates, confusion matrices, human-vs-LLM κ | Implemented and tested (matches sklearn/statsmodels; undefined κ reported as undefined) | `kappa.py`, `scripts/06_compute_kappa.py`; `test_judge_statistics.py` |
| REVIEW and source/reference conflict escalation audit | Implemented: review-reason codes, reference-aware change flag, ID-only review queue | `council.build_council_rows`, `export.write_review_queue` |
| Human-label calibration gate | Implemented (schema, ids, minimum 50 / target 100 per Raouf's rule, decided vs REVIEW counts, lock, independence via run manifest, construct statement); labels themselves are Raşit's (blind annotator) | `calibration.py` |
| Safe export & figures | Implemented (allowlist, mock never under `results/`/`figures/`) | `export.py`, `figures.py` |
| Jev (TypeSafe AI) bonus judge client | Disabled guard only at the submission: not part of the council and not run; **blocked** on an official API contract and access (`docs/open-items.md` item 12). After the deadline (2026-12-14) the guard was given the TypeSafe request code from `feat/jev-judge` and run once as an exploratory judge (`results/exploratory_judges/jev/`) | `jev.py` |
| Offline end-to-end mock benchmark | Run, zh→tr and tr→zh, synthetic only | `synthetic.py`, `docs/judging.md` §10 |
| Judge input builder (`paired_test_300.jsonl`) | Implemented and tested; refuses unrecorded system pairs, mock/changed runs, coverage gaps and sources that do not match the committed hashes | `pairs.py`, `scripts/build_judge_pairs.py`; `test_judge_pairs.py` |
| Live-run readiness checker and runbook | Implemented and tested (READY / BLOCKED / MISSING / INVALID, offline, no secrets) | `readiness.py`, `scripts/check_judge_readiness.py`, `docs/JUDGE_RUNBOOK.md`; `test_judge_readiness.py` |
| Review of PR #8 (human-label export) | Published 2026-12-10 (comment review, integration tested with synthetic data) | PR #8 review |
| Live judge run and `results/kappa_report.json` | **Done (by Raouf)**: Raouf ran the NIM judge alone (Claude and Gemini not run) on the 100 human-labelled items, all three rounds, finished 14 Dec 2026; `results/kappa_report.json`; the council run still needs `docs/open-items.md` items 11, 13, 14, 15 | n/a |
| Documentation & presentation handoff | Done | `docs/judging.md`, `docs/contracts/judgments.md`, presentation handoff note (commits `2089026`, `ca7e753`; removed from the final tree on 14 December 2026 as internal preparation material) |

Test record (2026-12-10, Python 3.12.12): baseline on PR #6 head 207 passed / 1 skipped; after this work 318 passed /
1 skipped; `verify_submission.py` exit 0. Integration pass (same day, evening): 341 passed / 1 skipped; with PR #8 merged in a
scratch branch 536 passed / 1 skipped; 300-item synthetic rehearsal exit 0.

Credit note: the original runner, swap remapping, council rule, retry/partial-file design, Gemini pair guard and
first kappa report are Raouf's (PR #6). Everything listed above as implemented is Mohamed's addition on top
(six commits on PR #10, 10 Dec 2026). PR #8 is Raouf's (all its commits are by `afel6`); Mohamed's part there is
the 10 Dec review. While Mohamed was unavailable, Raouf resolved the merge conflicts and made the final fixes on both
PR #8 and PR #10 before merging them; on PR #10 these are `e7d6ef8` and `ae021fa` (merges with `main`), `b994d86`
(readiness fix) and `2b79142`, `37908a0` (annotator wording).
