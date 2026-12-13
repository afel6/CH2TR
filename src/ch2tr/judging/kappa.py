"""Swap-remapped Cohen's kappa, Fleiss' kappa, agreement rates, confusion matrices, and human-vs-LLM agreement.

Conventions (docs/judging.md, "Statistical methods"):
  * Every label is a system label (DIRECT, PIVOT, TIE, REVIEW) after remapping A/B with the round's mapping.
  * Kappa is undefined when chance agreement p_e equals 1 (every rating is the same single label); it is then
    reported as None with status "undefined", never as a perfect 1.0 or a 0.0.
  * "per_vote" rates count (judge, item) ratings; "per_item" rates count council rows. They are never mixed.
  * Wilson score intervals for proportions; the asymptotic SE for Cohen's kappa; a seeded percentile bootstrap over
    items for Fleiss' kappa. All intervals are 95%.
  * Cohen's kappa is computed directly ((p_o - p_e) / (1 - p_e) over the four labels; equal to
    sklearn.metrics.cohen_kappa_score with labels=LABELS) and Fleiss' kappa with the Fleiss (1971) formula (equal to
    statsmodels.stats.inter_rater.fleiss_kappa); tests/test_judge_statistics.py checks both equalities.
"""

from __future__ import annotations

import math
import random
from collections import Counter
from typing import Any, Collection

from ch2tr.data.diagnostics import is_diagnostic_id
from ch2tr.judging.council import aggregate_council_round, aggregate_round1_round2, remap_verdict_to_system, round_mapping
from ch2tr.utils.logging import die

LABELS = ["DIRECT", "PIVOT", "TIE", "REVIEW"]
Z95 = 1.96
BOOTSTRAP_SEED = 20261214
BOOTSTRAP_N = 1000
HEADLINE_STRATUM = "headline: FLORES+ devtest items only (diagnostics never pooled)"
DIAGNOSTIC_STRATUM = "diagnostics (Chinese-original, mostly AI-drafted): report only after the outside native check"
HUMAN_CONSTRUCT_NOTE = (
    "human = blind monolingual Turkish preference (no hop-2 EN->TR pass was run); LLM judge(s) = zh-source adequacy; "
    "related but not the same construct, so this is a sanity check, not judge calibration"
)
MCHUGH_NOTE = (
    "McHugh (2012) interpretation bands (rules of thumb only): "
    "0.60-0.80 substantial, >0.80 near-perfect, <0.60 warning."
)
RATE_BASIS_NOTE = (
    "per_vote rates count (judge, item) ratings and pool judges; per_item rates count council rows (one per item). "
    "pct_consistent, pct_swapped_flip_disagreements, pct_tie and pct_review are per_vote."
)


def mchugh_band(kappa: float | None) -> str:
    if kappa is None:
        return "undefined"
    if kappa > 0.80:
        return "near-perfect (>0.80, McHugh 2012 rule of thumb)"
    if kappa >= 0.60:
        return "substantial (0.60-0.80, McHugh 2012 rule of thumb)"
    return "warning (<0.60, McHugh 2012 rule of thumb)"


def wilson_ci(k: int, n: int) -> list[float] | None:
    if n <= 0:
        return None
    p = k / n
    denom = 1 + Z95**2 / n
    centre = (p + Z95**2 / (2 * n)) / denom
    half = Z95 * math.sqrt(p * (1 - p) / n + Z95**2 / (4 * n * n)) / denom
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


def rate(k: int, n: int) -> dict[str, Any]:
    return {"k": k, "n": n, "pct": round(100.0 * k / n, 2) if n else None, "ci95": wilson_ci(k, n)}


def _agreement(y1: list[str], y2: list[str]) -> tuple[float, float]:
    """Observed agreement po and chance agreement pe over LABELS."""
    n = len(y1)
    po = sum(1 for a, b in zip(y1, y2) if a == b) / n
    c1, c2 = Counter(y1), Counter(y2)
    pe = sum((c1[lbl] / n) * (c2[lbl] / n) for lbl in LABELS)
    return po, pe


def kappa_ci95(kappa: float, po: float, pe: float, n: int) -> tuple[float | None, float | None]:
    """Asymptotic 95% CI for Cohen's kappa: SE = sqrt(po(1-po) / (n(1-pe)^2)); undefined when pe == 1."""
    if n <= 0 or pe >= 1.0:
        return None, None
    se = math.sqrt(po * (1.0 - po) / (n * (1.0 - pe) ** 2))
    return round(max(-1.0, kappa - Z95 * se), 4), round(min(1.0, kappa + Z95 * se), 4)


def cohen_kappa(y1: list[str], y2: list[str]) -> dict[str, Any]:
    """Cohen's kappa with p_o, p_e, n, status and asymptotic CI. kappa None when undefined (p_e == 1) or empty."""
    if len(y1) != len(y2):
        raise ValueError("Cohen's kappa needs paired ratings of equal length")
    n = len(y1)
    if n == 0:
        return {"kappa": None, "po": None, "pe": None, "n": 0, "status": "undefined: no items", "ci95": None}
    po, pe = _agreement(y1, y2)
    if pe >= 1.0 - 1e-12:
        return {"kappa": None, "po": round(po, 4), "pe": round(pe, 4), "n": n,
                "status": "undefined: expected agreement is 1 (a single label throughout)", "ci95": None}
    k = (po - pe) / (1.0 - pe)
    low, high = kappa_ci95(k, po, pe, n)
    return {"kappa": round(k, 4), "po": round(po, 4), "pe": round(pe, 4), "n": n, "status": "defined",
            "ci95": [low, high]}


def _safe_cohen_kappa(y1: list[str], y2: list[str]) -> float | None:
    return cohen_kappa(y1, y2)["kappa"]


def _fleiss_value(table: list[list[int]]) -> float | None:
    n_items = len(table)
    if n_items == 0:
        return None
    m = sum(table[0])
    if m < 2 or any(sum(row) != m for row in table):
        return None
    p_j = [sum(row[j] for row in table) / (n_items * m) for j in range(len(LABELS))]
    p_e = sum(p * p for p in p_j)
    if p_e >= 1.0 - 1e-12:
        return None
    p_bar = sum((sum(c * c for c in row) - m) / (m * (m - 1)) for row in table) / n_items
    return (p_bar - p_e) / (1.0 - p_e)


def fleiss_kappa(rater_lists: list[list[str]]) -> dict[str, Any]:
    """Fleiss' kappa over items rated by every rater, with a seeded bootstrap CI. kappa None when undefined."""
    if len(rater_lists) < 2 or not rater_lists[0]:
        return {"kappa": None, "n_items": len(rater_lists[0]) if rater_lists else 0, "n_raters": len(rater_lists),
                "status": "undefined: needs at least 2 raters and 1 item", "ci95": None}
    n_items = len(rater_lists[0])
    table = [[sum(1 for r in rater_lists if r[i] == lbl) for lbl in LABELS] for i in range(n_items)]
    value = _fleiss_value(table)
    if value is None:
        return {"kappa": None, "n_items": n_items, "n_raters": len(rater_lists),
                "status": "undefined: expected agreement is 1 (a single label throughout)", "ci95": None}
    rng = random.Random(BOOTSTRAP_SEED)
    boots = []
    for _ in range(BOOTSTRAP_N):
        sample = [table[rng.randrange(n_items)] for _ in range(n_items)]
        b = _fleiss_value(sample)
        if b is not None:
            boots.append(b)
    ci = None
    if len(boots) >= BOOTSTRAP_N // 2:
        boots.sort()
        ci = [round(boots[int(0.025 * (len(boots) - 1))], 4), round(boots[int(0.975 * (len(boots) - 1))], 4)]
    return {"kappa": round(value, 4), "n_items": n_items, "n_raters": len(rater_lists), "status": "defined",
            "ci95": ci, "ci_method": f"percentile bootstrap over items, {BOOTSTRAP_N} resamples, seed {BOOTSTRAP_SEED}",
            "bootstrap_defined_resamples": len(boots)}


def _confusion_4x4(y1: list[str], y2: list[str]) -> dict[str, dict[str, int]]:
    mat = {a: {b: 0 for b in LABELS} for a in LABELS}
    for a, b in zip(y1, y2):
        if a in mat and b in mat[a]:
            mat[a][b] += 1
    return mat


def _system_label(rec: dict[str, Any], round_num: int, judge: str) -> str:
    """The row's system label, after checking its mapping and stored label agree with the round (else exit 2)."""
    canonical = round_mapping(round_num)
    mapping = rec.get("mapping")
    if mapping is not None and mapping != canonical:
        die(f"Judge '{judge}' round {round_num} item '{rec.get('id')}': mapping {mapping} is not {canonical}",
            exit_code=2)
    stored = rec.get("verdict_system")
    if "verdict" in rec:
        try:
            derived = remap_verdict_to_system(str(rec["verdict"]), canonical)
        except ValueError:
            die(f"Judge '{judge}' round {round_num} item '{rec.get('id')}': invalid verdict", exit_code=2)
        if stored is not None and stored != derived:
            die(f"Judge '{judge}' round {round_num} item '{rec.get('id')}': verdict_system {stored!r} does not match "
                f"verdict {rec['verdict']!r} under the round mapping", exit_code=2)
        return derived
    if stored not in LABELS:
        die(f"Judge '{judge}' round {round_num} item '{rec.get('id')}': no valid verdict", exit_code=2)
    return str(stored)


def _index(rows: list[dict[str, Any]], judge: str, round_num: int) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for r in rows:
        rid = str(r["id"])
        if rid in out:
            die(f"Judge '{judge}' round {round_num}: duplicate item id '{rid}'", exit_code=2)
        out[rid] = r
    return out


def _subset(by_judge: dict[str, list[dict[str, Any]]] | None, diagnostic: bool) -> dict[str, list[dict[str, Any]]]:
    """One stratum's rows per judge; a judge with none there (Gemini on FLORES+ items) is left out of that stratum."""
    subsets = {j: [r for r in rows if is_diagnostic_id(r["id"]) == diagnostic] for j, rows in (by_judge or {}).items()}
    return {j: rows for j, rows in subsets.items() if rows}


def compute_kappa_report(
    round1_by_judge: dict[str, list[dict[str, Any]]],
    round2_by_judge: dict[str, list[dict[str, Any]]],
    round3_by_judge: dict[str, list[dict[str, Any]]] | None = None,
    human_labels: list[dict[str, Any]] | None = None,
    supplementary_judges: Collection[str] = (),
) -> dict[str, Any]:
    """Headline report over FLORES+ devtest items only, plus a separate diagnostics stratum (never pooled).

    supplementary_judges (e.g. a Jev judge) are reported beside the council, never inside its votes or kappas.
    """
    human_dev = [h for h in human_labels or [] if not is_diagnostic_id(h["id"])]
    human_diag = [h for h in human_labels or [] if is_diagnostic_id(h["id"])]
    report = _kappa_core(
        _subset(round1_by_judge, False), _subset(round2_by_judge, False),
        _subset(round3_by_judge, False) or None, human_dev or None, supplementary_judges,
    )
    report["stratum"] = HEADLINE_STRATUM
    diag_r1 = _subset(round1_by_judge, True)
    diag_report = None
    if any(diag_r1.values()):
        diag_report = _kappa_core(
            diag_r1, _subset(round2_by_judge, True), _subset(round3_by_judge, True) or None, human_diag or None,
            supplementary_judges,
        )
        diag_report["stratum"] = DIAGNOSTIC_STRATUM
    report["diagnostics_stratum"] = diag_report
    return report


def _human_section(
    human_labels: list[dict[str, Any]], council_final: dict[str, str], council_r3: dict[str, str]
) -> dict[str, Any] | None:
    h_map: dict[str, str] = {}
    for r in human_labels:
        rid = str(r["id"])
        label = str(r.get("verdict_system", "")).upper()
        if rid in h_map:
            die(f"Human labels: duplicate id '{rid}'", exit_code=2)
        if label not in LABELS:
            die(f"Human labels: item '{rid}' has an invalid verdict_system", exit_code=2)
        h_map[rid] = label
    shared = sorted(set(h_map) & set(council_final))
    if not shared:
        return None
    y_h = [h_map[i] for i in shared]
    out: dict[str, Any] = {}
    for name, council in (("reference_free_final", council_final), ("reference_aware_r3", council_r3)):
        if not council:
            continue
        y_llm = [council[i] for i in shared]
        ck = cohen_kappa(y_h, y_llm)
        out[name] = {**ck, "band": mchugh_band(ck["kappa"]), "confusion_matrix_human_rows": _confusion_4x4(y_h, y_llm)}
    main = out["reference_free_final"]
    return {
        "n_items": len(shared),
        "n_human_labels_without_judgment": len(set(h_map) - set(council_final)),
        "n_judged_items_without_human_label": len(set(council_final) - set(h_map)),
        "cohens_kappa": main["kappa"],
        "kappa_status": main["status"],
        "ci95_low": main["ci95"][0] if main["ci95"] else None,
        "ci95_high": main["ci95"][1] if main["ci95"] else None,
        "ci_method": "asymptotic SE sqrt(po(1-po)/(n(1-pe)^2)), kappa +/- 1.96 SE, clipped to [-1, 1]",
        "band": main["band"],
        "construct_note": HUMAN_CONSTRUCT_NOTE,
        "confusion_matrix": main["confusion_matrix_human_rows"],
        "by_council_decision": out,
    }


def _kappa_core(
    round1_by_judge: dict[str, list[dict[str, Any]]],
    round2_by_judge: dict[str, list[dict[str, Any]]],
    round3_by_judge: dict[str, list[dict[str, Any]]] | None = None,
    human_labels: list[dict[str, Any]] | None = None,
    supplementary_judges: Collection[str] = (),
) -> dict[str, Any]:
    """All agreement statistics for one stratum."""
    all_judges = sorted(set(round1_by_judge) & set(round2_by_judge))
    judges = [j for j in all_judges if j not in set(supplementary_judges)]
    supplementary = [j for j in all_judges if j in set(supplementary_judges)]
    if set(round1_by_judge) != set(round2_by_judge):
        die(f"Judges differ between Round 1 {sorted(round1_by_judge)} and Round 2 {sorted(round2_by_judge)}",
            exit_code=2)
    if not judges:
        die("Need at least one council judge present in both Round 1 and Round 2.", exit_code=2)
    if not round1_by_judge[judges[0]]:
        die("No judged items in this stratum (headline = FLORES+ devtest ids).", exit_code=2)

    idx1 = {j: _index(round1_by_judge[j], j, 1) for j in all_judges}
    idx2 = {j: _index(round2_by_judge[j], j, 2) for j in all_judges}
    idx3 = {j: _index(rows, j, 3) for j, rows in (round3_by_judge or {}).items()}
    item_ids = sorted(idx1[judges[0]])
    for j in all_judges:
        if sorted(idx1[j]) != sorted(idx2[j]):
            die(f"Round 1 and Round 2 item IDs do not match for judge '{j}'.", exit_code=2)
        if sorted(idx1[j]) != item_ids:  # votes are paired by item below
            die(f"Judges '{j}' and '{judges[0]}' hold different items in this stratum.", exit_code=2)
        if j in idx3 and sorted(idx3[j]) != item_ids:
            die(f"Round 3 item IDs do not match Rounds 1-2 for judge '{j}'.", exit_code=2)
    if idx3 and set(idx3) != set(all_judges):
        die(f"Round 3 judges {sorted(idx3)} differ from Rounds 1-2 judges {all_judges}.", exit_code=2)

    sys1 = {j: [_system_label(idx1[j][i], 1, j) for i in item_ids] for j in all_judges}
    sys2 = {j: [_system_label(idx2[j][i], 2, j) for i in item_ids] for j in all_judges}
    sys3 = {j: [_system_label(idx3[j][i], 3, j) for i in item_ids] for j in idx3}
    pos1 = {j: [str(idx1[j][i].get("verdict", "")) for i in item_ids] for j in all_judges}
    pos2 = {j: [str(idx2[j][i].get("verdict", "")) for i in item_ids] for j in all_judges}
    n = len(item_ids)

    per_judge_swap: dict[str, Any] = {}
    confusion: dict[str, Any] = {}
    all_r1: list[str] = []
    all_r2: list[str] = []
    for j in all_judges:
        y1, y2 = sys1[j], sys2[j]
        if j in judges:
            all_r1.extend(y1)
            all_r2.extend(y2)
        ck = cohen_kappa(y1, y2)
        consistent = sum(1 for a, b in zip(y1, y2) if a == b)
        flips = sum(1 for a, b in zip(y1, y2) if {a, b} == {"DIRECT", "PIVOT"})
        positional = pos1[j] + pos2[j]
        a_votes = sum(1 for v in positional if v == "A")
        b_votes = sum(1 for v in positional if v == "B")
        per_judge_swap[j] = {
            "cohens_kappa": ck["kappa"],
            "kappa_status": ck["status"],
            "ci95": ck["ci95"],
            "observed_agreement": ck["po"],
            "band": mchugh_band(ck["kappa"]),
            "pct_consistent": round(100.0 * consistent / n, 2),
            "pct_swapped_flip_disagreements": round(100.0 * flips / n, 2),
            "position_bias": {
                "share_A_among_A_or_B_votes": rate(a_votes, a_votes + b_votes) if any(positional) else None,
                "note": "50% expected without position bias; per_vote over Rounds 1 and 2",
            },
        }
        confusion[f"swap_{j}"] = _confusion_4x4(y1, y2)

    pooled = cohen_kappa(all_r1, all_r2)
    n_all = len(all_r1)
    overall_consistent = sum(1 for a, b in zip(all_r1, all_r2) if a == b)
    overall_flips = sum(1 for a, b in zip(all_r1, all_r2) if {a, b} == {"DIRECT", "PIVOT"})
    combined = Counter(all_r1 + all_r2)
    total_votes = len(all_r1) + len(all_r2)

    pairwise: dict[str, float | None] = {}
    pairwise_detail: dict[str, Any] = {}
    for rnd, sysr in ((1, sys1), (2, sys2), (3, sys3)):
        for a_i, ja in enumerate(judges):
            for jb in judges[a_i + 1:]:
                if ja not in sysr or jb not in sysr:
                    continue
                ck = cohen_kappa(sysr[ja], sysr[jb])
                key = f"{ja}_vs_{jb}_round{rnd}"
                pairwise[key] = ck["kappa"]
                pairwise_detail[key] = {**ck, "band": mchugh_band(ck["kappa"])}
                confusion[f"pair_{key}"] = _confusion_4x4(sysr[ja], sysr[jb])

    fleiss = {f"round{rnd}": fleiss_kappa([sysr[j] for j in judges if j in sysr])
              for rnd, sysr in ((1, sys1), (2, sys2), (3, sys3)) if sysr}

    council_r1 = {i: aggregate_council_round([sys1[j][k] for j in judges]) for k, i in enumerate(item_ids)}
    council_r2 = {i: aggregate_council_round([sys2[j][k] for j in judges]) for k, i in enumerate(item_ids)}
    council_final = {i: aggregate_round1_round2(council_r1[i], council_r2[i]) for i in item_ids}
    council_r3 = ({i: aggregate_council_round([sys3[j][k] for j in judges]) for k, i in enumerate(item_ids)}
                  if sys3 else {})

    vote_dist = {f"round{rnd}": {j: dict(Counter(sysr[j])) for j in sysr}
                 for rnd, sysr in ((1, sys1), (2, sys2), (3, sys3)) if sysr}

    r3_section: dict[str, Any] | None = None
    r3_conflict_pct: float | None = None
    if idx3:
        conflict_votes = [bool(idx3[j][i].get("source_ref_conflict") is True) for j in judges for i in item_ids]
        conflict_items = [any(idx3[j][i].get("source_ref_conflict") is True for j in judges) for i in item_ids]
        changed = [council_r3[i] != council_final[i] for i in item_ids]
        r3_conflict_pct = rate(sum(conflict_votes), len(conflict_votes))["pct"]
        r3_section = {
            "source_ref_conflict_per_vote": rate(sum(conflict_votes), len(conflict_votes)),
            "source_ref_conflict_per_item": rate(sum(conflict_items), n),
            "preference_change_per_item": rate(sum(changed), n),
            "preference_change_note": "items whose reference-aware council (Round 3) differs from the reference-free "
                                      "final (Rounds 1+2); the reference-free decision is kept, not overwritten",
            "preference_change_per_judge_vs_round1": {
                j: rate(sum(1 for a, b in zip(sys1[j], sys3[j]) if a != b), n) for j in judges
            },
        }

    supplementary_section = None
    if supplementary:
        supplementary_section = {
            j: {
                "swap": per_judge_swap[j],
                "agreement_with_council_final_round1": {
                    **cohen_kappa(sys1[j], [council_final[i] for i in item_ids]),
                },
            }
            for j in supplementary
        }

    final_review = sum(1 for v in council_final.values() if v == "REVIEW")
    needs_review = sum(
        1 for i in item_ids
        if council_final[i] == "REVIEW"
        or (idx3 and any(idx3[j][i].get("source_ref_conflict") is True for j in judges))
        or (council_r3 and council_r3[i] != council_final[i])
    )
    return {
        "n_items": n,
        "labels": LABELS,
        "council_judges": judges,
        "supplementary_judges": supplementary,
        "interpretation_note": MCHUGH_NOTE,
        "rate_basis_note": RATE_BASIS_NOTE,
        "swap_remapped_cohens_kappa": pooled["kappa"],
        "swap_kappa_detail": pooled,
        "swap_band": mchugh_band(pooled["kappa"]),
        "pct_consistent": round(100.0 * overall_consistent / n_all, 2),
        "pct_swapped_flip_disagreements": round(100.0 * overall_flips / n_all, 2),
        "position_flip_per_vote": rate(overall_flips, n_all),
        "pct_tie": round(100.0 * combined.get("TIE", 0) / max(1, total_votes), 2),
        "pct_review": round(100.0 * combined.get("REVIEW", 0) / max(1, total_votes), 2),
        "per_judge_swap": {j: per_judge_swap[j] for j in judges},
        "pairwise_kappa": pairwise,
        "pairwise_detail": pairwise_detail,
        "council_fleiss_kappa": fleiss.get("round1", {}).get("kappa"),
        "council_fleiss_band": mchugh_band(fleiss.get("round1", {}).get("kappa")),
        "fleiss_by_round": fleiss,
        "vote_distributions_per_vote": vote_dist,
        "council_distributions_per_item": {
            "round1": dict(Counter(council_r1.values())),
            "round2": dict(Counter(council_r2.values())),
            **({"round3_reference_aware": dict(Counter(council_r3.values()))} if council_r3 else {}),
            "final_reference_free": dict(Counter(council_final.values())),
        },
        "council_final_distribution": dict(Counter(council_final.values())),
        "council_review_rate_per_item": rate(final_review, n),
        "needs_human_review_per_item": rate(needs_review, n),
        "round3_source_ref_conflict_pct": r3_conflict_pct,
        "round3": r3_section,
        "supplementary": supplementary_section,
        "human_vs_llm_kappa": _human_section(human_labels, council_final, council_r3) if human_labels else None,
        "confusion_matrices": confusion,
    }
