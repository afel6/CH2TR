# Blockers — Raouf's Part Only (`afel6`)

Each line below tracks a blocker specifically on Raouf's Lead / Integration / QA deliverables.

- **Collaborator invite acceptance:** Teammates (`Sam-Ali23`, `Devinci101`, `abdu3061`, `mokamaleldin`, `Rxd3`) must accept their GitHub Write-access collaborator invites on `afel6/CH2TR` before pushing their feature branches.
- **Day 3 blinded annotation inputs:** Populating `evals/human_blind_template.csv` (60 devtest + 40 diagnostic items) depends on Almutesim's `test_300.jsonl` and Omar's blinded Direct/Pivot + intermediate English outputs. Producing `evals/human_blind_labels.jsonl` is not Raouf's blocker: since 2026-12-12 (team decision) the blind annotator is Raşit Isaoglu (`Rxd3`), the team's linguistics lead and a native Turkish speaker; he is a team member, not an independent external annotator (`BLOCKED.md` item 6).
- **Outside native Chinese–Turkish spot-checker:** Recruiting an external native speaker to validate 20–30 items (including agent-drafted diagnostics) is still needed before Day 4/5 QA sign-off.
- **Professor confirmation on JAG judge:** No verified LLM-as-a-Judge abstention repo named "JAG" exists on Hugging Face/arXiv/GitHub; awaiting professor's exact repo URL if JAG is ever to be considered post-critical-path.
- **Hugging Face gated access for full QA rerun:** not Raouf's step; Raouf does no Hugging Face login. Almutesim (`Sam-Ali23`) accepts the `openlanguagedata/flores_plus` terms and Abdullah (`abdu3061`) the `Unbabel/wmt22-cometkiwi-da` terms, each running `hf auth login` on their own account. A full QA rerun waits on where those steps run (`BLOCKED.md` items 4 and 10).
