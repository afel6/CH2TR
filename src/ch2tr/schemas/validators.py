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
    for key in ("id", "system", "direction", "hypothesis"):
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


PROMPT_VERSIONS = ("v1", "v2")
# Prompt versions a judge run may use; v1-batch sends the v1 text for several items per call (v1 reply schema).
RUN_PROMPT_VERSIONS = ("v1", "v2", "v1-batch", "v1-batch-terse")
# v2 (Mohamed, proposed 2026-12-10): closed code lists replace free-text error lists, so the safe export can carry
# them and no model-written text has to leave the machine. Direction-neutral; prompts explain them per direction.
ERROR_CODES = (
    "mistranslation",
    "omission",
    "addition_hallucination",
    "named_entity_error",
    "number_date_error",
    "negation_error",
    "entity_relation_error",
    "aspect_tense_error",
    "pronoun_gender_error",
    "classifier_measure_word_error",
    "idiom_cultural_error",
    "segmentation_error",
    "case_marking_error",
    "morphology_error",
    "vowel_harmony_error",
    "word_order_error",
    "evidentiality_error",
    "grammar_error",
    "fluency_error",
    "register_error",
    "script_error",
    "wrong_target_language",
    "source_copy",
    "untranslated_segment",
    "english_calque",
)
CONFLICT_TYPES = (
    "reference_omission",
    "reference_addition",
    "reference_entity_error",
    "reference_meaning_change",
    "reference_ambiguity",
    "source_ambiguity",
)
MAX_RATIONALE_CHARS = 2000
MAX_LIST_ITEMS = 25
MAX_LIST_ITEM_CHARS = 300


def _check_version(version: str) -> None:
    if version not in PROMPT_VERSIONS:
        raise ValueError(f"Unsupported prompt version: {version!r} (expected one of {list(PROMPT_VERSIONS)})")


def _code_list_errors(rec: dict[str, Any], field: str, allowed: tuple[str, ...]) -> list[str]:
    val = rec.get(field)
    if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
        return [f"Field {field} must be a list of strings"]
    errs = []
    unknown = sorted({x for x in val if x not in allowed})
    if unknown:
        errs.append(f"Field {field} has {len(unknown)} code(s) outside the allowed list")
    if len(set(val)) != len(val):
        errs.append(f"Field {field} repeats a code")
    return errs


def validate_judgment_record(rec: dict[str, Any], round_num: int, version: str = "v1") -> list[str]:
    _check_version(version)
    errors: list[str] = []
    verdict = rec.get("verdict")
    if verdict not in VALID_VERDICTS:
        errors.append(f"Invalid verdict (expected one of {sorted(VALID_VERDICTS)})")
    rationale = rec.get("rationale")
    if not isinstance(rationale, str) or not rationale.strip():
        errors.append("Missing or empty rationale")
    elif len(rationale) > MAX_RATIONALE_CHARS:
        errors.append(f"Rationale longer than {MAX_RATIONALE_CHARS} characters")

    if round_num in (1, 2):
        for flag in ("target_lang_ok_A", "target_lang_ok_B"):
            if not isinstance(rec.get(flag), bool):
                errors.append(f"Field {flag} must be boolean")
        if version == "v1":
            for list_field in ("errors_A", "errors_B"):
                val = rec.get(list_field)
                if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
                    errors.append(f"Field {list_field} must be a list of strings")
                elif len(val) > MAX_LIST_ITEMS or any(len(x) > MAX_LIST_ITEM_CHARS for x in val):
                    errors.append(f"Field {list_field} is too long")
        else:
            for list_field in ("error_codes_A", "error_codes_B"):
                errors += _code_list_errors(rec, list_field, ERROR_CODES)
    elif round_num == 3:
        conflict = rec.get("source_ref_conflict")
        if not isinstance(conflict, bool):
            errors.append("Field source_ref_conflict must be boolean")
        if version == "v1":
            note = rec.get("conflict_note")
            if not isinstance(note, str) or not note.strip():
                errors.append("Field conflict_note must be a non-empty string")
        else:
            code_errs = _code_list_errors(rec, "conflict_types", CONFLICT_TYPES)
            errors += code_errs
            if not code_errs and isinstance(conflict, bool) and conflict != bool(rec["conflict_types"]):
                errors.append("source_ref_conflict must be true exactly when conflict_types is non-empty")
    else:
        errors.append(f"Unsupported round number: {round_num}")
    return errors


def judgment_json_schema(round_num: int, version: str = "v1") -> dict[str, Any]:
    """JSON Schema for one judge reply, mirroring validate_judgment_record (structured outputs)."""
    _check_version(version)
    string_list = {"type": "array", "items": {"type": "string"}}
    props: dict[str, Any] = {"verdict": {"type": "string", "enum": sorted(VALID_VERDICTS)}}
    if round_num in (1, 2):
        props |= {"target_lang_ok_A": {"type": "boolean"}, "target_lang_ok_B": {"type": "boolean"}}
        if version == "v1":
            props |= {"errors_A": string_list, "errors_B": string_list}
        else:
            codes = {"type": "array", "items": {"type": "string", "enum": list(ERROR_CODES)}}
            props |= {"error_codes_A": codes, "error_codes_B": codes}
    elif round_num == 3:
        props["source_ref_conflict"] = {"type": "boolean"}
        if version == "v1":
            props["conflict_note"] = {"type": "string"}
        else:
            props["conflict_types"] = {"type": "array", "items": {"type": "string", "enum": list(CONFLICT_TYPES)}}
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
