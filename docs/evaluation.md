# Evaluation Methodology & Metrics — CH2TR

## Why Multiple Metrics?

Turkish is agglutinative (rich case, tense, evidentiality, and possessive suffixes) and Chinese has no whitespace word boundaries. A single surface metric misleads:

- **sacreBLEU (`13a` vs `--tokenize zh`)**: On Turkish targets, `13a` penalizes valid morphological inflection; on Chinese targets (reverse `tr → zh`), default `13a` is catastrophically broken. Measured with **sacreBLEU 2.6.0**: an identical Chinese hypothesis scores **13a BLEU 0.00 vs. `zh` BLEU 100.0**. Therefore `--tokenize zh` is **mandatory** for any Chinese target.
- **chrF++ (`word_order=2`)**: Character + word n-gram F-score that gives partial credit for Turkish agglutinative morphology.
- **COMETKiwi (`Unbabel/wmt22-cometkiwi-da`, CC-BY-NC-SA, gated)**: **Primary neural metric** (reference-free quality estimation). Same unverified out-of-distribution caveat as COMET-da below.
- **COMET-da (`Unbabel/wmt22-comet-da`, Apache-2.0)**: Reference-based neural metric. **Caveat (unverified):** the model card does not list training pairs (it says only that it builds on XLM-R), so `zh → tr` scores are treated as likely out-of-distribution (OOD) and labelled as such.
- **METEOR (`nltk`)**: Exact-match-only diagnostic. NLTK's default stemmer (Porter) and synonym stage (WordNet, which also needs a network download) are English-only, so CH2TR passes an identity stemmer and no synonyms; Chinese targets are matched on characters. Not a quality metric.

## Metric Summary Table

| Metric | Target `tr` (`zh → tr`) | Target `zh` (`tr → zh`) | Role & Caveats |
|---|---|---|---|
| sacreBLEU (`2.6.0`) | `tokenize="13a"` | **`tokenize="zh"` (mandatory)** | Standard lexical baseline; `13a` fails on Chinese |
| chrF++ | `word_order=2` | `word_order=2` | Primary lexical metric for agglutinative Turkish |
| COMETKiwi | `Unbabel/wmt22-cometkiwi-da` | `Unbabel/wmt22-cometkiwi-da` | **Primary neural metric** (reference-free, gated) |
| COMET-da | `Unbabel/wmt22-comet-da` | `Unbabel/wmt22-comet-da` | Secondary neural metric (likely **pair-OOD** for `zh → tr`, unverified) |
| METEOR | `nltk` (exact-match only) | `nltk` (exact-match only, characters) | Supplementary diagnostic; no stemming or synonyms |

## Statistical Testing & Reproducibility

- Paired bootstrap 95% confidence intervals and p-values between Direct vs. Pivot (and greedy vs. beam=4) use **`--paired-bs-n 3000`** and seed 42 (the default of `paired_bootstrap_ci`, `src/ch2tr/evaluation/metrics.py:162`, not overridden by `04_eval_metrics.py`), resampling segment scores. Reported for chrF++ only; COMET-da and COMETKiwi CIs (`--with-comet`) were not run for this submission, so their differences are point estimates. Every system must be scored on the same devtest items, or `04_eval_metrics.py` stops.
- Every metrics CSV header records the exact **Python version** and **sacreBLEU version** (`2.6.0`). CPython 3.12 introduced Neumaier summation in float `sum()`, causing small score differences between Python 3.11 and 3.12 (not between 3.12 and 3.14). Every scoring run therefore uses Python 3.12 (`04_eval_metrics.py` refuses others); CI runs 3.11 for unit tests only.
- BLEU uses `13a` (Turkish target) or `zh` (Chinese target). sacreBLEU's `flores200` tokenizer is not used; it is one language-agnostic SentencePiece model and takes no language code.
