"""SHA-256 exact-match and character n-gram overlap leakage audit."""

from __future__ import annotations

import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ch2tr.utils.hashing import sha256_text, write_json


def _char_ngrams(text: str, n: int = 5) -> set[str]:
    cleaned = "".join(unicodedata.normalize("NFC", text).split())
    if len(cleaned) < n:
        return {cleaned} if cleaned else set()
    return {cleaned[i : i + n] for i in range(len(cleaned) - n + 1)}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / len(a | b)


def compute_leakage_audit(
    train_texts: list[str],
    eval_sets: dict[str, list[str]],
    ngram_n: int = 5,
    jaccard_threshold: float = 0.85,
) -> dict[str, Any]:
    """Check exact SHA-256 and character n-gram overlap between train_texts and eval_sets,
    plus pairwise exact SHA-256 disjointness across eval_sets."""
    train_hashes = {sha256_text(t) for t in train_texts if t.strip()}
    train_ngrams = [_char_ngrams(t, n=ngram_n) for t in train_texts if t.strip()]

    exact_overlaps: list[dict[str, Any]] = []
    ngram_overlaps: list[dict[str, Any]] = []
    eval_hash_maps: dict[str, set[str]] = {}
    counts_checked: dict[str, int] = {"train_or_val": len(train_texts)}

    for split_name, texts in eval_sets.items():
        counts_checked[split_name] = len(texts)
        split_hashes: set[str] = set()
        for idx, text in enumerate(texts):
            h = sha256_text(text)
            split_hashes.add(h)
            if h in train_hashes:
                exact_overlaps.append({"split": split_name, "index": idx, "sha256": h})
            elif train_ngrams:
                ng = _char_ngrams(text, n=ngram_n)
                for t_idx, t_ng in enumerate(train_ngrams):
                    sim = _jaccard(ng, t_ng)
                    if sim >= jaccard_threshold:
                        ngram_overlaps.append(
                            {
                                "split": split_name,
                                "index": idx,
                                "train_index": t_idx,
                                "jaccard": round(sim, 4),
                            }
                        )
                        break
        eval_hash_maps[split_name] = split_hashes

    cross_split_overlaps: list[dict[str, Any]] = []
    names = sorted(eval_hash_maps.keys())
    for i, name_a in enumerate(names):
        for name_b in names[i + 1 :]:
            shared = eval_hash_maps[name_a] & eval_hash_maps[name_b]
            if shared:
                cross_split_overlaps.append(
                    {"split_a": name_a, "split_b": name_b, "shared_count": len(shared)}
                )

    total_overlaps = len(exact_overlaps) + len(ngram_overlaps) + sum(
        x["shared_count"] for x in cross_split_overlaps
    )

    return {
        "audit_version": "1.0",
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ngram_n": ngram_n,
        "jaccard_threshold": jaccard_threshold,
        "counts_checked": counts_checked,
        "exact_overlaps_found": len(exact_overlaps),
        "ngram_overlaps_found": len(ngram_overlaps),
        "cross_split_overlaps": cross_split_overlaps,
        "overlaps_found": total_overlaps,
        "certificate": "ZERO_OVERLAP_VERIFIED" if total_overlaps == 0 else "LEAKAGE_DETECTED",
    }


def audit_all_pairs(
    dev: list[str],
    devtest: list[str],
    diagnostics: list[str],
    diagnostics_reverse: list[str],
    ngram_n: int = 5,
    jaccard_threshold: float = 0.85,
) -> dict[str, Any]:
    """Review M6 pairs on NFC text: dev vs devtest, and diagnostics (both files) vs dev + devtest (exact + n-gram).

    No tuning set exists: beam=4 is fixed a priori and greedy vs beam=4 is reported only.
    """
    dev_vs_devtest = compute_leakage_audit(dev, {"devtest": devtest}, ngram_n, jaccard_threshold)
    diag_vs_flores = compute_leakage_audit(
        dev + devtest,
        {"diagnostics_primary": diagnostics, "diagnostics_reverse": diagnostics_reverse},
        ngram_n,
        jaccard_threshold,
    )
    total = dev_vs_devtest["overlaps_found"] + diag_vs_flores["overlaps_found"]
    return {
        "audit_version": "1.1",
        "timestamp_utc": dev_vs_devtest["timestamp_utc"],
        "ngram_n": ngram_n,
        "jaccard_threshold": jaccard_threshold,
        "text_normalisation": "NFC",
        "counts_checked": {
            "train_or_val": len(dev),
            "devtest": len(devtest),
            "diagnostics_primary": len(diagnostics),
            "diagnostics_reverse": len(diagnostics_reverse),
        },
        "pairs": {"dev_vs_devtest": dev_vs_devtest, "diagnostics_vs_dev_devtest": diag_vs_flores},
        "tuning_set": "none (beam=4 fixed a priori; greedy vs beam=4 reported only)",
        "overlaps_found": total,
        "certificate": "ZERO_OVERLAP_VERIFIED" if total == 0 else "LEAKAGE_DETECTED",
    }


def save_leakage_audit(audit: dict[str, Any], path: str | Path) -> None:
    write_json(path, audit)
