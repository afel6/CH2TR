# Contribution Record — Abdalraouf Alkabir

- **Role:** Lead, Integration & QA
- **Student ID:** 2309015482
- **GitHub Login:** `afel6`

## Owned Paths

- `README.md`, `SUBMISSION.md`, `TEAM_TASKS.md`, `CONTRIBUTING.md`, `LICENSE`, `NOTICE`
- `.github/`, `configs/`, `scripts/verify_submission.py`, `scripts/check_env.py`
- `evals/human_blind_template.csv`, `evals/README.md` (blind annotation template and protocol; the blind labels in `evals/human_blind_labels.jsonl` are by Raşit Isaoglu since 2026-12-12)

## Deliverables & Status

| Deliverable | Status | Evidence / PR |
|---|---|---|
| Initial repository scaffold on `main` | Done | Initial scaffold commit |
| `scripts/verify_submission.py`, `scripts/check_env.py`, & `scripts/06_compute_kappa.py` offline verification | Done | `main` (verified with `pytest -q`) |
| CI workflows (`packaging.yml`, `adaptation.yml`) | Done | Initial scaffold commit |
| Registration payloads (`zh→tr` primary, `ar→tr` fallback) | Done | `docs/registration_payloads.md` |
| 100-item blinded human annotation template (60 devtest + 40 diagnostic) | Done | `evals/human_blind_template.csv`, `evals/README.md` |
| README story skeleton & Raouf-scoped `BLOCKERS.md` | Done | `README.md`, `BLOCKERS.md` |
| Hop-2 (en→tr) & monolingual Turkish blind labels (100 items) | Handed over | Annotator changed to Raşit Isaoglu on 2026-12-12 (team decision); see `contributions/Rasit_Isaoglu_2309015397_Rxd3.md` |
| Final integration, fresh-clone QA & submission sign-off | Not started | Pending Phase 6 runs |
