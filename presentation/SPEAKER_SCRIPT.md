# CH2TR Speaker Script (Skeleton)

> Pre-results planning scaffold: it contains no results, and the final deck replaces it. Results are in [results/final/report.md](../results/final/report.md).

Target length: **12–15 minutes** (6 presenters, ~2 minutes each).

## Slide 1 — Story & Hook (Raşit)
- [ ] Introduce the core question: when translating Simplified Chinese to Turkish, does pivoting through English help or quietly erase meaning?
- [ ] Highlight kinship, politeness (`您` → `siz`), evidentiality (`听说` → `-miş`), and the BLEU `13a` Chinese tokenization trap.

## Slide 2 — Language Pair (Raşit)
- [ ] Contrast isolating SVO Chinese, English SVO pivot, and agglutinative SOV Turkish.

## Slide 3 — Data & Leakage Audit (Almutesim)
- [ ] Present FLORES+ v5.0 (997 dev / 1,012 devtest), `cmn_Hans` vs. `zho_Hans`, `test_300` stratification, and zero-overlap SHA-256 audit.

## Slide 4 — Translation Systems (Omar)
- [ ] Present NLLB-600M, M2M100-418M, OPUS-MT pivot chain, intermediate English logging, and greedy vs. beam=4 latency.

## Slide 5 — Automatic Metrics (Abdullah)
- [ ] Present sacreBLEU (`13a` / `--tokenize zh`), chrF++, COMETKiwi, COMET-da OOD caveat, and paired bootstrap CIs.

## Slides 6–7 — Judge Council & Kappa (Mohamed)
- [ ] Explain stateless Rounds 1–3, A/B swap remapping, 2-of-3 majority on diagnostics and NIM–Claude agreement on FLORES+ items (Gemini never sees FLORES+), REVIEW escalation, Cohen's κ, and Fleiss' κ.

## Slides 8–9 — MQM Errors & Six Contrast Cases (Raşit)
- [ ] Walk through MQM error breakdown and the 6 contrast cases.

## Slides 10–12 — Bonuses, Honest Limitations & Reproducibility (Raouf)
- [ ] Summarize honest limitations (no Chinese speaker on team, COMET-da OOD, JAG unverified; reverse `tr → zh` and diagnostic-suite results not reported) and fresh-clone reproducibility (`verify_submission.py`).
