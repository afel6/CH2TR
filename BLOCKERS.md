# Blockers — Raouf's Part Only (`afel6`)

Each line below tracks a blocker specifically on Raouf's Lead / Integration / QA deliverables.

- **Collaborator invite acceptance:** Teammates (`Sam-Ali23`, `Devinci101`, `abdu3061`, `mokamaleldin`, `Rxd3`) must accept their GitHub Write-access collaborator invites on `afel6/CH2TR` before pushing their feature branches.
- **Day 3 blinded annotation inputs:** Populating `evals/human_blind_template.csv` (60 devtest + 40 diagnostic items) and producing `evals/human_blind_labels.jsonl` depends on Almutesim's `test_300.jsonl` and Omar's blinded Direct/Pivot + intermediate English outputs.
- **Outside native Chinese–Turkish spot-checker:** Recruiting an external native speaker to validate 20–30 items (including agent-drafted diagnostics) is still needed before Day 4/5 QA sign-off.
- **Professor confirmation on JAG judge:** No verified LLM-as-a-Judge abstention repo named "JAG" exists on Hugging Face/arXiv/GitHub; awaiting professor's exact repo URL if JAG is ever to be considered post-critical-path.
- **Hugging Face gated access for full QA rerun:** No local `HF_TOKEN` is configured on this machine; Raouf must accept gated terms for `openlanguagedata/flores_plus` and `Unbabel/wmt22-cometkiwi-da` and run `hf auth login` before running a full end-to-end QA reproduction. Gated, secret and paid steps (with exact commands) are tracked in `BLOCKED.md`.
