"""Swap-remapped Cohen's kappa, Fleiss' kappa, confusion matrices, and human-vs-LLM agreement."""

from __future__ import annotations

import math
from collections import Counter
from typing import Any

from ch2tr.data.diagnostics import is_diagnostic_id
from ch2tr.judging.council import aggregate_council_round, aggregate_round1_round2, remap_verdict_to_system
from ch2tr.utils.logging import die

LABELS = ["DIRECT", "PIVOT", "TIE", "REVIEW"]
Z95 = 1.96
HEADLINE_STRATUM = "headline: FLORES+ devtest items only (diagnostics never pooled)"
DIAGNOSTIC_STRATUM = "diagnostics (Chinese-original, mostly agent-drafted): report only after the outside native check"
HUMAN_CONSTRUCT_NOTE = (
    "human = hop-2 EN->TR adequacy + TR fluency (blind); LLM council = zh-source adequacy; "
    "related but not the same construct, so this is a sanity check, not judge calibration"
)
MCHUGH_NOTE = (
    "McHugh (2012) interpretation bands (rules of thumb only): "
    "0.60-0.80 substantial, >0.80 near-perfect, <0.60 warning."
)


def mchugh_band(kappa: float | None) -> str:
    if kappa is None:
        return "undefined"
    if kappa > 0.80:
        return "near-perfect (>0.80, McHugh 2012 rule of thumb)"
    if kappa >= 0.60:
        return "substantial (0.60-0.80, McHugh 2012 rule of thumb)"
    return "warning (<0.60, McHugh 2012 rule of thumb)"


def _safe_cohen_kappa(y1: list[str], y2: list[str]) -> float:
    try:
        from sklearn.metrics import cohen_kappa_score  # type: ignore
    except ImportError:
        die("Package 'scikit-learn' is required for Cohen's kappa.", exit_code=2)
    if y1 == y2 and len(set(y1)) == 1:
        return 1.0
    val = float(cohen_kappa_score(y1, y2, labels=LABELS))
    return 0.0 if val != val else round(val, 4)


def _confusion_4x4(y1: list[str], y2: list[str]) -> dict[str, dict[str, int]]:
    mat = {a: {b: 0 for b in LABELS} for a in LABELS}
    for a, b in zip(y1, y2):
        if a in mat and b in mat[a]:
            mat[a][b] += 1
    return mat


def _fleiss_kappa(rater_lists: list[list[str]]) -> float | None:
    if len(rater_lists) < 2 or not rater_lists[0]:
        return None
    try:
        import numpy as np  # type: ignore
        from statsmodels.stats.inter_rater import fleiss_kappa  # type: ignore
    except ImportError:
        die("Packages 'statsmodels' and 'numpy' are required for Fleiss' kappa.", exit_code=2)

    n_items = len(rater_lists[0])
    table = np.zeros((n_items, len(LABELS)), dtype=int)
    for i in range(n_items):
        for rater in rater_lists:
            lbl = rater[i]
            if lbl in LABELS:
                table[i, LABELS.index(lbl)] += 1
    # Check degenerate constant agreement across all items/raters
    col_sums = table.sum(axis=0)
    if (col_sums > 0).sum() <= 1:
        return 1.0
    val = float(fleiss_kappa(table))
    return 0.0 if val != val else round(val, 4)


def _extract_system_label(rec: dict[str, Any], default_mapping: dict[str, str]) -> str:
    if "verdict_system" in rec and rec["verdict_system"] in LABELS:
        return str(rec["verdict_system"])
    mapping = rec.get("mapping") or default_mapping
    return remap_verdict_to_system(str(rec["verdict"]), mapping)


def kappa_ci95(kappa: float, po: float, pe: float, n: int) -> tuple[float | None, float | None]:
    """Asymptotic 95% CI for Cohen's kappa: SE = sqrt(po(1-po) / (n(1-pe)^2)); undefined when pe == 1."""
    if n <= 0 or pe >= 1.0:
        return None, None
    se = math.sqrt(po * (1.0 - po) / (n * (1.0 - pe) ** 2))
    return round(max(-1.0, kappa - Z95 * se), 4), round(min(1.0, kappa + Z95 * se), 4)


def _agreement(y1: list[str], y2: list[str]) -> tuple[float, float]:
    """Observed agreement po and chance agreement pe over LABELS."""
    n = len(y1)
    po = sum(1 for a, b in zip(y1, y2) if a == b) / n
    c1, c2 = Counter(y1), Counter(y2)
    pe = sum((c1[lbl] / n) * (c2[lbl] / n) for lbl in LABELS)
    return po, pe


def _subset(by_judge: dict[str, list[dict[str, Any]]] | None, diagnostic: bool) -> dict[str, list[dict[str, Any]]]:
    """One stratum's rows per judge; a judge with none there (Gemini on FLORES+ items) is left out of that stratum."""
    subsets = {j: [r for r in rows if is_diagnostic_id(r["id"]) == diagnostic] for j, rows in (by_judge or {}).items()}
    return {j: rows for j, rows in subsets.items() if rows}


def compute_kappa_report(
    round1_by_judge: dict[str, list[dict[str, Any]]],
    round2_by_judge: dict[str, list[dict[str, Any]]],
    round3_by_judge: dict[str, list[dict[str, Any]]] | None = None,
    human_labels: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Headline report over FLORES+ devtest items only, plus a separate diagnostics stratum (never pooled)."""
    human_dev = [h for h in human_labels or [] if not is_diagnostic_id(h["id"])]
    human_diag = [h for h in human_labels or [] if is_diagnostic_id(h["id"])]
    report = _kappa_core(
        _subset(round1_by_judge, False), _subset(round2_by_judge, False),
        _subset(round3_by_judge, False) or None, human_dev or None,
    )
    report["stratum"] = HEADLINE_STRATUM
    diag_r1 = _subset(round1_by_judge, True)
    diag_report = None
    if any(diag_r1.values()):
        diag_report = _kappa_core(
            diag_r1, _subset(round2_by_judge, True), _subset(round3_by_judge, True) or None, human_diag or None
        )
        diag_report["stratum"] = DIAGNOSTIC_STRATUM
    report["diagnostics_stratum"] = diag_report
    return report


def _kappa_core(
    round1_by_judge: dict[str, list[dict[str, Any]]],
    round2_by_judge: dict[str, list[dict[str, Any]]],
    round3_by_judge: dict[str, list[dict[str, Any]]] | None = None,
    human_labels: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute swap-remapped Cohen's kappa, Fleiss' kappa, 4x4 confusion matrices, and human-vs-LLM kappa."""
    judges = sorted(set(round1_by_judge.keys()) & set(round2_by_judge.keys()))
    if not judges:
        die("Need at least one judge present in both Round 1 and Round 2.", exit_code=2)
    if not round1_by_judge[judges[0]]:
        die("No judged items in this stratum (headline = FLORES+ devtest ids).", exit_code=2)

    r1_map = {"A": "DIRECT", "B": "PIVOT"}
    r2_map = {"A": "PIVOT", "B": "DIRECT"}

    per_judge_swap: dict[str, Any] = {}
    r1_sys_by_judge: dict[str, list[str]] = {}
    r2_sys_by_judge: dict[str, list[str]] = {}
    confusion_matrices: dict[str, Any] = {}

    all_r1: list[str] = []
    all_r2: list[str] = []
    item_ids = [str(r["id"]) for r in round1_by_judge[judges[0]]]

    for j in judges:
        r1_rows = sorted(round1_by_judge[j], key=lambda x: str(x["id"]))
        r2_rows = sorted(round2_by_judge[j], key=lambda x: str(x["id"]))
        if [str(x["id"]) for x in r1_rows] != [str(x["id"]) for x in r2_rows]:
            die(f"Round 1 and Round 2 item IDs do not match for judge '{j}'.", exit_code=2)
        if [str(x["id"]) for x in r1_rows] != sorted(item_ids):  # votes are paired by position below
            die(f"Judges '{j}' and '{judges[0]}' hold different items in this stratum.", exit_code=2)
        y1 = [_extract_system_label(r, r1_map) for r in r1_rows]
        y2 = [_extract_system_label(r, r2_map) for r in r2_rows]
        r1_sys_by_judge[j] = y1
        r2_sys_by_judge[j] = y2
        all_r1.extend(y1)
        all_r2.extend(y2)

        k = _safe_cohen_kappa(y1, y2)
        consistent = sum(1 for a, b in zip(y1, y2) if a == b)
        flips = sum(1 for a, b in zip(y1, y2) if {a, b} == {"DIRECT", "PIVOT"})
        n = len(y1)
        per_judge_swap[j] = {
            "cohens_kappa": k,
            "band": mchugh_band(k),
            "pct_consistent": round(100.0 * consistent / n, 2),
            "pct_swapped_flip_disagreements": round(100.0 * flips / n, 2),
        }
        confusion_matrices[f"swap_{j}"] = _confusion_4x4(y1, y2)

    overall_swap_k = _safe_cohen_kappa(all_r1, all_r2)
    n_all = len(all_r1)
    overall_consistent = round(100.0 * sum(1 for a, b in zip(all_r1, all_r2) if a == b) / n_all, 2)
    overall_flips = round(
        100.0 * sum(1 for a, b in zip(all_r1, all_r2) if {a, b} == {"DIRECT", "PIVOT"}) / n_all, 2
    )
    combined_counts = Counter(all_r1 + all_r2)
    total_votes = len(all_r1) + len(all_r2)

    pairwise_kappa: dict[str, float] = {}
    for i, ja in enumerate(judges):
        for jb in judges[i + 1 :]:
            pairwise_kappa[f"{ja}_vs_{jb}_round1"] = _safe_cohen_kappa(
                r1_sys_by_judge[ja], r1_sys_by_judge[jb]
            )
            confusion_matrices[f"pair_{ja}_vs_{jb}_round1"] = _confusion_4x4(
                r1_sys_by_judge[ja], r1_sys_by_judge[jb]
            )

    fleiss_r1 = _fleiss_kappa([r1_sys_by_judge[j] for j in judges])

    # Council majority per item across Round 1 & Round 2
    council_final: dict[str, str] = {}
    for idx, iid in enumerate(sorted(item_ids)):
        r1_maj = aggregate_council_round([r1_sys_by_judge[j][idx] for j in judges])
        r2_maj = aggregate_council_round([r2_sys_by_judge[j][idx] for j in judges])
        council_final[iid] = aggregate_round1_round2(r1_maj, r2_maj)

    r3_conflict_rate: float | None = None
    if round3_by_judge:
        conflicts = 0
        r3_total = 0
        for rows in round3_by_judge.values():
            for r in rows:
                r3_total += 1
                if r.get("source_ref_conflict") is True:
                    conflicts += 1
        r3_conflict_rate = round(100.0 * conflicts / max(1, r3_total), 2)

    human_vs_llm: dict[str, Any] | None = None
    if human_labels:
        h_map = {str(r["id"]): str(r["verdict_system"]).upper() for r in human_labels}
        shared_ids = sorted(set(h_map.keys()) & set(council_final.keys()))
        if shared_ids:
            y_h = [h_map[i] for i in shared_ids]
            y_llm = [council_final[i] for i in shared_ids]
            hk = _safe_cohen_kappa(y_h, y_llm)
            low, high = kappa_ci95(hk, *_agreement(y_h, y_llm), n=len(shared_ids))
            human_vs_llm = {
                "n_items": len(shared_ids),
                "cohens_kappa": hk,
                "ci95_low": low,
                "ci95_high": high,
                "ci_method": "asymptotic SE sqrt(po(1-po)/(n(1-pe)^2)), kappa +/- 1.96 SE, clipped to [-1, 1]",
                "band": mchugh_band(hk),
                "construct_note": HUMAN_CONSTRUCT_NOTE,
                "confusion_matrix": _confusion_4x4(y_h, y_llm),
            }

    return {
        "n_items": len(item_ids),
        "labels": LABELS,
        "interpretation_note": MCHUGH_NOTE,
        "swap_remapped_cohens_kappa": overall_swap_k,
        "swap_band": mchugh_band(overall_swap_k),
        "pct_consistent": overall_consistent,
        "pct_swapped_flip_disagreements": overall_flips,
        "pct_tie": round(100.0 * combined_counts.get("TIE", 0) / max(1, total_votes), 2),
        "pct_review": round(100.0 * combined_counts.get("REVIEW", 0) / max(1, total_votes), 2),
        "per_judge_swap": per_judge_swap,
        "pairwise_kappa": pairwise_kappa,
        "council_fleiss_kappa": fleiss_r1,
        "council_fleiss_band": mchugh_band(fleiss_r1),
        "council_final_distribution": dict(Counter(council_final.values())),
        "round3_source_ref_conflict_pct": r3_conflict_rate,
        "human_vs_llm_kappa": human_vs_llm,
        "confusion_matrices": confusion_matrices,
    }
