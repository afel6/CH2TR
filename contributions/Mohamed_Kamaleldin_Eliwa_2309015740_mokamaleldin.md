# Contribution Record — Mohamed Kamaleldin Eliwa

- **Role:** Judge Engineer
- **Student ID:** 2309015740
- **GitHub Login:** `mokamaleldin`

## Owned Paths

- `src/ch2tr/judging/`, `src/ch2tr/schemas/`
- `scripts/05_run_judges.py`, `scripts/06_compute_kappa.py`
- `configs/judges.yaml`
- `results/kappa_report.json`

## Deliverables & Status

Work branch: `feat/mohamed-judge-engineering` (based on Raouf's unmerged PR #6, `feat/judge-runner`). Not merged.

| Deliverable | Status | Evidence / PR |
|---|---|---|
| Stateless Rounds 1–3 council runner | Built on Raouf's PR #6 runner; extended with run manifests, row-level checkpoints, verified resume, tr→zh direction, safe failure codes | `src/ch2tr/judging/council.py`, `manifest.py`; tests `test_judge_security_resume.py` |
| Strict JSON validation & dry run | Implemented and tested (duplicate keys, truncation, refusals, fence policy, v2 closed code lists); `--dry-run --mock` passes offline | `parsing.py`, `schemas/validators.py`; `test_judge_parsing_prompts.py` |
| Chinese–Turkish judge prompts (v2, both directions, injection-safe) | Implemented and tested; **proposed PROTOCOL v1.2, awaiting Raouf's approval** (BLOCKED.md item 13) | `prompts.py`, `docs/judging.md` §3 |
| Dataset protection and provider authorization (fail closed) | Implemented and tested | `provenance.py`, `council.items_for_judge`, `live_authorization_blockers` |
| Swap-remapped Cohen's κ, pairwise κ, Fleiss' κ, CIs, rates, confusion matrices, human-vs-LLM κ | Implemented and tested (matches sklearn/statsmodels; undefined κ reported as undefined) | `kappa.py`, `scripts/06_compute_kappa.py`; `test_judge_statistics.py` |
| REVIEW and source/reference conflict escalation audit | Implemented: review-reason codes, reference-aware change flag, ID-only review queue | `council.build_council_rows`, `export.write_review_queue` |
| Human-label calibration gate | Implemented (schema, ids, 100-label count, lock, independence via run manifest, construct statement); labels themselves are Raouf's | `calibration.py` |
| Safe export & figures | Implemented (allowlist, mock never under `results/`/`figures/`) | `export.py`, `figures.py` |
| Jev (TypeSafe AI) optional judge | Guarded scaffold only, disabled; **blocked** on official API contract and access (BLOCKED.md item 12) | `jev.py` |
| Offline end-to-end mock benchmark | Run, zh→tr and tr→zh, synthetic only | `synthetic.py`, `docs/judging.md` §10 |
| Live judge run and `results/kappa_report.json` | **Not run — blocked** (BLOCKED.md items 2, 3, 5, 6, 11, 13, 14) | — |
| Documentation & presentation handoff | Done | `docs/judging.md`, `docs/contracts/judgments.md`, `presentation/JUDGE_HANDOFF.md` |

Test record (2026-12-10, Python 3.12.12): baseline on PR #6 head 207 passed / 1 skipped; after this work 318 passed /
1 skipped; `verify_submission.py` exit 0.

Credit note: the original runner, swap remapping, council rule, retry/partial-file design, Gemini pair guard and
first kappa report are Raouf's (PR #6). Everything listed above as implemented is Mohamed's addition on top.
