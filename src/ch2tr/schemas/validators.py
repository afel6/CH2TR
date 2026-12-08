"""JSONL schema validators for CH2TR records."""

from __future__ import annotations

from typing import Any

VALID_VERDICTS = {"A", "B", "TIE", "REVIEW"}
VALID_SYSTEM_LABELS = {"DIRECT", "PIVOT", "TIE", "REVIEW"}
VALID_AUTHORSHIP = {
    "seed-from-research-report",
    "drafted-by-agent-pattern, unchecked",
    "verified-native-spotcheck",
}


def validate_diagnostic_record(rec: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    required = ["id", "category", "source_zh", "reference_tr", "phenomenon", "failure_mode", "authorship"]
    for key in required:
        if key not in rec or not isinstance(rec[key], str) or not rec[key].strip():
            errors.append(f"Missing or empty string field: {key}")
    if rec.get("authorship") not in VALID_AUTHORSHIP:
        errors.append(f"Invalid authorship: {rec.get('authorship')!r}")
    return errors


def validate_translation_record(rec: dict[str, Any], require_intermediate_en: bool = False) -> list[str]:
    errors: list[str] = []
    for key in ("id", "system", "direction", "source", "hypothesis"):
        if key not in rec or not isinstance(rec[key], str) or not rec[key].strip():
            errors.append(f"Missing or empty string field: {key}")
    if require_intermediate_en:
        inter = rec.get("intermediate_en")
        if not isinstance(inter, str) or not inter.strip():
            errors.append("Pivot translation record must include non-empty intermediate_en")
    if "num_beams" in rec and (not isinstance(rec["num_beams"], int) or rec["num_beams"] < 1):
        errors.append("num_beams must be a positive integer")
    if "latency_sec" in rec and (not isinstance(rec["latency_sec"], (int, float)) or rec["latency_sec"] < 0):
        errors.append("latency_sec must be a non-negative number")
    return errors


def validate_judgment_record(rec: dict[str, Any], round_num: int) -> list[str]:
    errors: list[str] = []
    verdict = rec.get("verdict")
    if verdict not in VALID_VERDICTS:
        errors.append(f"Invalid verdict: {verdict!r} (expected one of {sorted(VALID_VERDICTS)})")
    rationale = rec.get("rationale")
    if not isinstance(rationale, str) or not rationale.strip():
        errors.append("Missing or empty rationale")

    if round_num in (1, 2):
        for flag in ("target_lang_ok_A", "target_lang_ok_B"):
            if not isinstance(rec.get(flag), bool):
                errors.append(f"Field {flag} must be boolean")
        for list_field in ("errors_A", "errors_B"):
            val = rec.get(list_field)
            if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
                errors.append(f"Field {list_field} must be a list of strings")
    elif round_num == 3:
        if not isinstance(rec.get("source_ref_conflict"), bool):
            errors.append("Field source_ref_conflict must be boolean")
        note = rec.get("conflict_note")
        if not isinstance(note, str) or not note.strip():
            errors.append("Field conflict_note must be a non-empty string")
    else:
        errors.append(f"Unsupported round number: {round_num}")
    return errors


def judgment_json_schema(round_num: int) -> dict[str, Any]:
    """JSON Schema for one judge reply, mirroring validate_judgment_record (structured outputs)."""
    string_list = {"type": "array", "items": {"type": "string"}}
    props: dict[str, Any] = {"verdict": {"type": "string", "enum": sorted(VALID_VERDICTS)}}
    if round_num in (1, 2):
        props |= {
            "target_lang_ok_A": {"type": "boolean"},
            "target_lang_ok_B": {"type": "boolean"},
            "errors_A": string_list,
            "errors_B": string_list,
        }
    elif round_num == 3:
        props |= {"source_ref_conflict": {"type": "boolean"}, "conflict_note": {"type": "string"}}
    else:
        raise ValueError(f"Unsupported round number: {round_num}")
    props["rationale"] = {"type": "string"}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def validate_kappa_report(report: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    required = [
        "swap_remapped_cohens_kappa",
        "pct_consistent",
        "pct_swapped_flip_disagreements",
        "pct_tie",
        "pct_review",
        "pairwise_kappa",
        "council_fleiss_kappa",
        "confusion_matrices",
        "interpretation_note",
    ]
    for key in required:
        if key not in report:
            errors.append(f"Missing kappa report key: {key}")
    return errors
