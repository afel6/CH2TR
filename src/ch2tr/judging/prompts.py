"""Exact frozen LLM-as-a-Judge prompts for Rounds 1–3. Do not reword."""

from __future__ import annotations

ROUND1_BLIND_PROMPT = (
    "You are an expert bilingual evaluator judging Simplified Chinese (zho_Hans) to Turkish (tur_Latn) machine translations. "
    "You are given a Chinese SOURCE sentence and two blind candidate Turkish translations, Translation A and Translation B.\n"
    "Assess both translations on: Meaning preservation & semantic accuracy (including who-did-what-to-whom entity relations, numbers, dates, negation, and aspect). "
    "Missing or hallucinated information. Turkish grammar, agglutinative morphology (case, tense, evidentiality), and fluency. "
    "Named entities, context consistency, and whether the output is genuinely in Turkish (flag source copying or wrong target language).\n"
    'Choose exactly ONE label: "A": Translation A is clearly better overall. "B": Translation B is clearly better overall. '
    '"TIE": Both translations are equally acceptable or equally flawed overall. '
    '"REVIEW": Insufficient evidence, unresolved ambiguity, or close trade-offs where confident preference is unsafe. Do not force a choice.\n'
    'Do not reward unnecessary verbosity. Return strict JSON only: {"verdict": "A|B|TIE|REVIEW", "target_lang_ok_A": true|false, '
    '"target_lang_ok_B": true|false, "errors_A": ["..."], "errors_B": ["..."], "rationale": "concise 2-sentence explanation"}\n'
    "SOURCE (zho_Hans): {source}\n"
    "Translation A (tur_Latn): {cand_a}\n"
    "Translation B (tur_Latn): {cand_b}"
)

ROUND3_REFERENCE_AWARE_PROMPT = (
    "You are conducting Round 3 (reference-aware audit) for Simplified Chinese (zho_Hans) to Turkish (tur_Latn) translation. "
    "Compare Translation A and Translation B against BOTH the Chinese SOURCE and the human Turkish REFERENCE.\n"
    "First check whether the REFERENCE itself omits information, mistranslates, or conflicts with the SOURCE. "
    "Evaluate meaning preservation, entity relationships, omissions/hallucinations, Turkish grammar/morphology, and named entities. "
    'Choose ONE label: "A", "B", "TIE", or "REVIEW" (select REVIEW if a source/reference conflict or ambiguity prevents confident judgment).\n'
    'Return strict JSON only: {"verdict": "A|B|TIE|REVIEW", "source_ref_conflict": true|false, '
    '"conflict_note": "none or brief explanation", "rationale": "concise 2-sentence explanation"}\n'
    "SOURCE (zho_Hans): {source}\n"
    "REFERENCE (tur_Latn): {reference}\n"
    "Translation A (tur_Latn): {cand_a}\n"
    "Translation B (tur_Latn): {cand_b}"
)


def format_round1_prompt(source: str, cand_a: str, cand_b: str) -> str:
    return (
        ROUND1_BLIND_PROMPT.replace("{source}", source)
        .replace("{cand_a}", cand_a)
        .replace("{cand_b}", cand_b)
    )


def format_round3_prompt(source: str, reference: str, cand_a: str, cand_b: str) -> str:
    return (
        ROUND3_REFERENCE_AWARE_PROMPT.replace("{source}", source)
        .replace("{reference}", reference)
        .replace("{cand_a}", cand_a)
        .replace("{cand_b}", cand_b)
    )
