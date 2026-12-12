# CH2TR Presentation — 12-Slide Outline

> Pre-results planning scaffold: it contains no results, and the final deck replaces it. Results are in [results/final/report.md](../results/final/report.md).

1. **Title & Story** — Direct (`zh → tr`) vs. English-Pivot (`zh → en → tr`): what gets lost when Chinese passes through English on its way to Turkish? (Kinship, politeness, evidentiality, and why BLEU lies about Chinese.)
2. **Why This Language Pair?** — Typological contrast (isolating SVO Chinese, analytic SVO English pivot, agglutinative SOV Turkish); English is never source or final target.
3. **Data & Integrity** — FLORES+ v5.0 (997 dev / 1,012 devtest), the `cmn_Hans` vs. `zho_Hans` trap, stratified `test_300` (250 + 50 diagnostics), SHA-256 zero-leakage audit.
4. **Translation Systems & Decoding** — NLLB-200-600M (direct vs. pivot, same weights), M2M100-418M (direct vs. pivot), OPUS-MT two-hop pivot (no direct `zh → tr` exists), greedy vs. beam=4 latency.
5. **Automatic Metrics & Statistical Rigor** — Why BLEU fails on Chinese (`13a` 0.00 vs. `zh` 100.0) and Turkish morphology; chrF++, COMETKiwi (primary neural), COMET-da (OOD caveat), paired bootstrap 95% CIs (`n=3000`).
6. **LLM-as-a-Judge Council** — PoLL-inspired panel: NIM + Claude Haiku 5.5 on every item, Gemini 3.5 Flash-Lite (free tier) on the team's diagnostics only (FLORES+ never goes to Gemini), stateless Rounds 1–3, A/B swap de-biasing, strict JSON, REVIEW escalation.
7. **Agreement & Kappa Audit** — Swap-remapped Cohen's κ, Fleiss' κ, position-bias confusion matrix, human-vs-LLM κ (McHugh 2012 bands as rules of thumb).
8. **MQM Error Analysis** — Error distribution across Accuracy, Fluency/Target Integrity, and Pragmatics/Context; where English pivot loses information.
9. **Six Contrast Cases** — Direct-wins, pivot-wins, both-fail, BLEU-wrong, judge-right, judge-wrong.
10. **Reverse Direction & Decoding Bonuses** — `tr → zh` results not reported in this submission, greedy vs. beam=4 quality-vs-latency trade-off, intermediate English error-propagation trace.
11. **Honest Limitations** — No Chinese speaker on team (hop-2 + monolingual validation; outside spot check planned, not done), COMET-da pair-OOD, agent-drafted diagnostics pending spot check (diagnostic-suite results not reported), English-original test data favours the pivot, JAG unverified, two-judge headline council (Gemini never sees FLORES+).
12. **Conclusions & What Next** — Key takeaways for low-resource non-English translation, reproducibility (`verify_submission.py`), and future work.
