# Configuration Directory

All adjustable experimental parameters live here rather than being hard-coded in scripts.

| Path | Purpose | Owner |
|---|---|---|
| `models.yaml` | Verified Hugging Face model IDs, language codes (`cmn_Hans` vs `zho_Hans`), decoding presets, dataset IDs | Raouf (`afel6`) / Omar (`Devinci101`) |
| `judges.yaml` | Judge council configuration (NIM slug chosen live and Claude Haiku 5.5 on every item; Gemini 3.5 Flash-Lite on team diagnostics only, never FLORES+), exact Round 1–3 prompts, aggregation & escalation rules | Mohamed (`mokamaleldin`) |
| `datasets/flores_zh_tr.json` | FLORES+ split counts (997 / 1,012), license, gated flag, leakage rules | Almutesim (`Sam-Ali23`) |
| `evaluation/metrics.json` | Frozen metric config (sacreBLEU 13a / `--tokenize zh`, chrF++, COMET IDs, bootstrap `n=3000`). Byte-exact (`-text`) in `.gitattributes`. | Abdullah (`abdu3061`) |
| `decoding/presets.json` | Greedy (`num_beams=1`) and beam (`num_beams=4`) presets | Omar (`Devinci101`) |
