# Blockers — Raouf's Part Only (`afel6`)

Each line below tracks a blocker specifically on Raouf's Lead / Integration / QA deliverables.

- **GitHub remote creation:** Raouf must create the empty `afel6/CH2TR` repository on GitHub before running `git remote add origin https://github.com/afel6/CH2TR.git` and `git push -u origin main`.
- **Day 3 blinded annotation inputs:** Populating `evals/human_blind_template.csv` (60 devtest + 40 diagnostic items) and producing `evals/human_blind_labels.jsonl` depends on Almutesim's `test_300.jsonl` and Omar's blinded Direct/Pivot + intermediate English outputs.
- **Outside native Chinese–Turkish spot-checker:** Recruiting an external native speaker to validate 20–30 items (including agent-drafted diagnostics) is still needed before Day 4/5 QA sign-off.
- **Professor confirmation on JAG judge:** No verified LLM-as-a-Judge abstention repo named "JAG" exists on Hugging Face/arXiv/GitHub; awaiting professor's exact repo URL if JAG is ever to be considered post-critical-path.
- **Hugging Face gated access for full QA rerun:** No local `HF_TOKEN` is configured on this machine; Raouf must accept gated terms for `openlanguagedata/flores_plus` and `Unbabel/wmt22-cometkiwi-da` and run `huggingface-cli login` before running a full end-to-end QA reproduction.
