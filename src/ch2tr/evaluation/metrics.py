"""Automatic MT evaluation metrics (sacreBLEU, chrF++, METEOR, COMET) and paired bootstrap."""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path
from typing import Any

from ch2tr.utils.env import gated_login_note
from ch2tr.utils.logging import die


SCORING_PYTHON = (3, 12)


def python_version_str() -> str:
    return f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"


def require_scoring_python(version: tuple[int, ...] | None = None) -> None:
    """Review M10: every scoring run uses Python 3.12 (3.12 changed float sum()); CI runs 3.11 for unit tests only."""
    major, minor = tuple(version or sys.version_info)[:2]
    if (major, minor) != SCORING_PYTHON:
        die(f"Scoring runs need Python 3.12, found {major}.{minor}. Create the venv with: py -3.12 -m venv .venv", exit_code=2)


def compute_bleu_chrf(
    hyps: list[str],
    refs: list[str],
    target_lang: str = "tr",
) -> dict[str, Any]:
    """Compute corpus sacreBLEU and chrF++ (word_order=2).

    Enforces tokenize='13a' for Turkish targets and mandatory tokenize='zh' for Chinese targets.
    """
    try:
        import sacrebleu  # type: ignore
    except ImportError:
        die("Package 'sacrebleu==2.6.0' is required for metric evaluation.", exit_code=2)

    if len(hyps) != len(refs) or not hyps:
        die(f"Length mismatch or empty inputs: hyps={len(hyps)}, refs={len(refs)}", exit_code=2)

    tokenize = "zh" if target_lang in ("zh", "zho_Hans", "cmn_Hans") else "13a"
    bleu_metric = sacrebleu.metrics.BLEU(tokenize=tokenize)
    chrf_metric = sacrebleu.metrics.CHRF(word_order=2)

    bleu_res = bleu_metric.corpus_score(hyps, [refs])
    chrf_res = chrf_metric.corpus_score(hyps, [refs])

    return {
        "bleu": round(float(bleu_res.score), 4),
        "bleu_signature": str(bleu_metric.get_signature()),
        "bleu_tokenize": tokenize,
        "chrf_pp": round(float(chrf_res.score), 4),
        "chrf_signature": str(chrf_metric.get_signature()),
        "python_version": python_version_str(),
        "sacrebleu_version": str(sacrebleu.__version__),
    }


def compute_sentence_chrf(hyps: list[str], refs: list[str]) -> list[float]:
    """Compute sentence-level chrF++ (word_order=2) for paired bootstrap."""
    try:
        import sacrebleu  # type: ignore
    except ImportError:
        die("Package 'sacrebleu==2.6.0' is required.", exit_code=2)
    chrf = sacrebleu.metrics.CHRF(word_order=2)
    return [float(chrf.sentence_score(h, [r]).score) for h, r in zip(hyps, refs)]


class _IdentityStemmer:
    """NLTK's default PorterStemmer is English; exact-match METEOR keeps every token as written (review M12)."""

    def stem(self, token: str) -> str:
        return token


class _NoSynonyms:
    """NLTK's default synonym stage is English WordNet (and a network download); exact-match METEOR skips it."""

    def synsets(self, _token: str) -> list[Any]:
        return []


def compute_meteor(hyps: list[str], refs: list[str], target_lang: str = "tr") -> dict[str, Any]:
    """Mean sentence-level exact-match METEOR (no stemming, no synonyms): a lexical diagnostic, not a quality metric."""
    try:
        from nltk.translate.meteor_score import meteor_score  # type: ignore
    except ImportError:
        return {"meteor": None, "meteor_note": "nltk not installed"}

    is_zh = target_lang in ("zh", "zho_Hans", "cmn_Hans")
    stemmer, synonyms = _IdentityStemmer(), _NoSynonyms()
    scores: list[float] = []
    for h, r in zip(hyps, refs):
        h_toks = list(h.strip()) if is_zh else h.strip().split()
        r_toks = list(r.strip()) if is_zh else r.strip().split()
        scores.append(float(meteor_score([r_toks], h_toks, stemmer=stemmer, wordnet=synonyms)))

    caveat = (
        "Exact-match METEOR on Chinese characters (no word segmentation, stemming or synonyms); diagnostic only."
        if is_zh
        else "Exact-match METEOR on whitespace tokens (NLTK's stemmer and WordNet are English-only); diagnostic only."
    )
    return {
        "meteor": round(sum(scores) / max(1, len(scores)), 4),
        "meteor_note": caveat,
    }


def compute_comet(
    sources: list[str],
    hyps: list[str],
    refs: list[str] | None,
    model_id: str,
    batch_size: int = 16,
    gpus: int = 0,
) -> dict[str, Any]:
    """Run COMET-da or gated COMETKiwi. Fails loudly (exit 2) if gated access is missing."""
    try:
        from comet import download_model, load_from_checkpoint  # type: ignore
    except ImportError:
        die("Package 'unbabel-comet' is required for COMET evaluation.", exit_code=2)

    try:
        ckpt_path = download_model(model_id)
    except Exception as exc:
        die(
            f"Failed to download COMET model '{model_id}'. If this is the gated model "
            f"'Unbabel/wmt22-cometkiwi-da': {gated_login_note('Unbabel/wmt22-cometkiwi-da')} "
            f"(stop here, as the BLOCKED.md stop rule says). Error: {exc}",
            exit_code=2,
        )

    model = load_from_checkpoint(ckpt_path)
    is_qe = "cometkiwi" in model_id.lower()
    if is_qe:
        data = [{"src": s, "mt": h} for s, h in zip(sources, hyps)]
    else:
        if refs is None:
            die(f"Reference-based COMET model '{model_id}' requires reference translations.", exit_code=2)
        data = [{"src": s, "mt": h, "ref": r} for s, h, r in zip(sources, hyps, refs)]

    out = model.predict(data, batch_size=batch_size, gpus=gpus)
    return {
        "model_id": model_id,
        "system_score": round(float(out.system_score), 4),
        "segment_scores": [float(x) for x in out.scores],
        "ood_caveat": (  # review L1: neither model card lists its training pairs
            "Unverified: the model card does not list training pairs; zh-tr is treated as likely out-of-distribution."
        ),
    }


def paired_bootstrap_ci(
    scores_a: list[float],
    scores_b: list[float],
    n_resamples: int = 3000,
    seed: int = 42,
) -> dict[str, float]:
    """Compute paired bootstrap mean difference (A - B), 95% CI, and two-sided p-value."""
    if len(scores_a) != len(scores_b) or not scores_a:
        die("Paired bootstrap requires equal-length non-empty score lists.", exit_code=2)

    n = len(scores_a)
    diffs = [a - b for a, b in zip(scores_a, scores_b)]
    observed = sum(diffs) / n

    rng = random.Random(seed)
    boot_means: list[float] = []
    for _ in range(n_resamples):
        total = 0.0
        for _ in range(n):
            total += diffs[rng.randrange(n)]
        boot_means.append(total / n)

    boot_means.sort()
    lo_idx = int(0.025 * (n_resamples - 1))
    hi_idx = int(0.975 * (n_resamples - 1))
    ge_zero = sum(1 for x in boot_means if x >= 0.0) / n_resamples
    le_zero = sum(1 for x in boot_means if x <= 0.0) / n_resamples
    p_value = min(1.0, 2.0 * min(ge_zero, le_zero))

    return {
        "mean_diff": round(observed, 4),
        "ci95_low": round(boot_means[lo_idx], 4),
        "ci95_high": round(boot_means[hi_idx], 4),
        "p_value": round(p_value, 6),
        "n_resamples": n_resamples,
    }


def write_metrics_csv(rows: list[dict[str, Any]], output_path: str | Path, sacrebleu_ver: str) -> None:
    """Write metrics summary CSV with Python and sacreBLEU versions in the header comment."""
    if not rows:
        die("No metric rows to write.", exit_code=2)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys())
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write(f"# python_version={python_version_str()} sacrebleu_version={sacrebleu_ver}\n")
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
