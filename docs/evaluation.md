# Evaluation Methodology & Metrics — CH2TR

## Why Multiple Metrics?

Turkish is agglutinative (rich case, tense, evidentiality, and possessive suffixes) and Chinese has no whitespace word boundaries. A single surface metric misleads:

- **sacreBLEU (`13a` vs `--tokenize zh`)**: On Turkish targets, `13a` penalizes valid morphological inflection; on Chinese targets (reverse `tr → zh`), default `13a` is catastrophically broken. Measured with **sacreBLEU 2.6.0**: an identical Chinese hypothesis scores **13a BLEU 0.00 vs. `zh` BLEU 100.0**; a one-character change scores **13a 0.00 vs. `zh` 80.91**. Therefore `--tokenize zh` is **mandatory** for any Chinese target.
- **chrF++ (`word_order=2`)**: Character + word n-gram F-score that gives partial credit for Turkish agglutinative morphology.
- **COMETKiwi (`Unbabel/wmt22-cometkiwi-da`, CC-BY-NC-SA, gated)**: **Primary neural metric** (reference-free quality estimation).
- **COMET-da (`Unbabel/wmt22-comet-da`, Apache-2.0)**: Reference-based neural metric. **Caveat:** `zh → tr` was **not** in its training pairs, so its `zh → tr` scores are treated as out-of-distribution (OOD) and explicitly labeled as such.
- **METEOR (`nltk`)**: Secondary lexical metric. Turkish is partially supported; **Chinese is not listed** (exact-match only for reverse `tr → zh`).

## Metric Summary Table

| Metric | Target `tr` (`zh → tr`) | Target `zh` (`tr → zh`) | Role & Caveats |
|---|---|---|---|
| sacreBLEU (`2.6.0`) | `tokenize="13a"` | **`tokenize="zh"` (mandatory)** | Standard lexical baseline; `13a` fails on Chinese |
| chrF++ | `word_order=2` | `word_order=2` | Primary lexical metric for agglutinative Turkish |
| COMETKiwi | `Unbabel/wmt22-cometkiwi-da` | `Unbabel/wmt22-cometkiwi-da` | **Primary neural metric** (reference-free, gated) |
| COMET-da | `Unbabel/wmt22-comet-da` | `Unbabel/wmt22-comet-da` | Secondary neural metric (**pair-OOD** for `zh → tr`) |
| METEOR | `nltk` | `nltk` (exact-match only) | Supplementary; Turkish partial, Chinese unlisted |

## Statistical Testing & Reproducibility

- Paired bootstrap 95% confidence intervals and p-values between Direct vs. Pivot (and greedy vs. beam=4) use **`--paired-bs-n 3000`**.
- Every metrics CSV header records the exact **Python version** and **sacreBLEU version** (`2.6.0`). CPython 3.12 introduced Neumaier summation in float `sum()`, causing small score differences between Python 3.11 and 3.12 (not between 3.12 and 3.14). Never compare scores across Python versions.
- BLEU uses `13a` (Turkish target) or `zh` (Chinese target). sacreBLEU's `flores200` tokenizer is not used; it is one language-agnostic SentencePiece model and takes no language code.
