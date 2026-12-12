"""Judge council runner (stateless Rounds 1–3), strict JSON parsing, and aggregation.

NIM and Claude judge every item; Gemini judges team diagnostics only, never FLORES+ (Raouf, 2026-12-08).
"""

from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Collection, NoReturn, Protocol

from ch2tr.data.diagnostics import is_diagnostic_id
from ch2tr.judging.prompts import format_round1_prompt, format_round3_prompt
from ch2tr.schemas.validators import judgment_json_schema, validate_judgment_record
from ch2tr.utils.hashing import sha256_file, sha256_text, write_jsonl
from ch2tr.utils.logging import die

ITEM_FIELDS = ("id", "source_zh", "reference_tr", "direct_tr", "pivot_tr")
DEFAULT_MAX_ATTEMPTS = 3  # configs/judges.yaml council.max_attempts when the key is absent
COUNCIL_FILE = "council.jsonl"
# Judge-rounds are written as partial_round<n>_<judge>.jsonl until the whole run succeeds: gitignored like every
# outputs/**/*.jsonl, never matched by 06_compute_kappa's round<n>_*.jsonl, and refused by 06 when present.
PARTIAL_PREFIX = "partial_"


class JudgeClient(Protocol):
    name: str
    flores_allowed: bool  # may this judge see FLORES+ text? A client without it gets team diagnostics only.

    def judge(self, prompt: str, round_num: int) -> str: ...


def parse_strict_json(raw_text: str, round_num: int) -> dict[str, Any]:
    """Parse strict JSON judge output and validate against the round schema."""
    text = raw_text.strip()
    if text.startswith("```"):
        lines = [ln for ln in text.splitlines() if not ln.strip().startswith("```")]
        text = "\n".join(lines).strip()
    try:
        obj = json.loads(text, parse_constant=_refuse_constant)
    except ValueError as exc:  # JSONDecodeError, or NaN/Infinity refused by _refuse_constant
        raise ValueError(f"Judge returned invalid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise ValueError("Judge JSON must be an object")
    errs = validate_judgment_record(obj, round_num=round_num)
    if not errs:
        unexpected = sorted(set(obj) - set(judgment_json_schema(round_num)["properties"]))
        errs = [f"Unexpected keys {unexpected}"] if unexpected else []
    if errs:
        raise ValueError(f"Judge JSON failed schema validation: {'; '.join(errs)}")
    return obj


def _refuse_constant(name: str) -> NoReturn:
    raise ValueError(f"non-standard constant {name} is not JSON")


def remap_verdict_to_system(verdict: str, mapping: dict[str, str]) -> str:
    """Map positional A/B verdicts back to system identities (DIRECT/PIVOT). TIE/REVIEW unchanged."""
    if verdict in ("TIE", "REVIEW"):
        return verdict
    if verdict in mapping:
        return mapping[verdict].upper()
    raise ValueError(f"Cannot remap verdict {verdict!r} with mapping {mapping!r}")


def aggregate_council_round(system_verdicts: list[str]) -> str:
    """Majority of 2 (of 3, or of 2 on FLORES+ items); REVIEW on any split or 2+ REVIEW votes; 1 vote (dry run) passes."""
    if not system_verdicts:
        return "REVIEW"
    counts = Counter(system_verdicts)
    if counts.get("REVIEW", 0) >= 2:
        return "REVIEW"
    top_label, top_count = counts.most_common(1)[0]
    if len(system_verdicts) >= 2 and top_count < 2:
        return "REVIEW"  # 3-way split, or a 1-1 split on the 2-judge FLORES+ panel (Gemini never sees FLORES+)
    return top_label


def aggregate_round1_round2(r1_majority: str, r2_majority: str) -> str:
    """Escalate to REVIEW if Round 1 and Round 2 system-remapped majorities flip."""
    if r1_majority != r2_majority:
        return "REVIEW"
    return r1_majority


class MockJudgeClient:
    """Deterministic offline judge for 10-item schema dry-runs and unit tests."""

    def __init__(self, name: str = "mock_judge", flores_allowed: bool = True) -> None:
        self.name = name
        self.flores_allowed = flores_allowed

    def judge(self, prompt: str, round_num: int) -> str:
        if round_num in (1, 2):
            payload = {
                "verdict": "A" if round_num == 1 else "B",
                "target_lang_ok_A": True,
                "target_lang_ok_B": True,
                "errors_A": [],
                "errors_B": ["minor register shift"],
                "rationale": "Candidate preserves meaning and Turkish morphology cleanly. Alternative shows minor register flattening.",
            }
        else:
            payload = {
                "verdict": "A",
                "source_ref_conflict": False,
                "conflict_note": "none",
                "rationale": "Reference aligns with source. Candidate A matches both source and reference more faithfully.",
            }
        return json.dumps(payload, ensure_ascii=False)


SDK_MAX_RETRIES = 6  # SDK-native exponential backoff on 429/5xx (rate-limited free tiers)
CLAUDE_MAX_TOKENS = 1024
MIN_HUMAN_LABELS = 50  # judge-calibration floor; labels are locked before any full judge run
GEMINI_ITEMS = "team_diagnostics_only"  # Raouf, 2026-12-08: no billed Gemini; FLORES+ never sent to Gemini (any tier)
# Free NIM endpoints that build.nvidia.com showed as deprecated on 2026-12-10
# (mistralai/mistral-large-4-1t-a52b: shuts down 2026-12-15). A tuple, so `in` compares by == and never hashes.
DEPRECATED_NIM_MODELS = (
    "deepseek-ai/deepseek-v3.2",
    "deepseek-ai/deepseek-v4.1-flash",
    "meta/muse-glimmer-30b",
    "mistralai/mistral-large-4-1t-a52b",
)


def live_judge_blockers(name: str, cfg: dict[str, Any]) -> list[str]:
    """Reasons a live judge must not run yet (human-owned decisions recorded in configs/judges.yaml)."""
    problems: list[str] = []
    if name == "nim_judge" and (cfg.get("slug_status") != "verified" or not cfg.get("slug_verified_on")):
        problems.append("NIM slug not verified live: set model, slug_status: verified, slug_verified_on")
    if name == "nim_judge" and cfg.get("model") in DEPRECATED_NIM_MODELS:
        problems.append(
            f"NIM model {cfg['model']} is a deprecated/shut-down free endpoint (build.nvidia.com, checked 2026-12-10); "
            "replace it before any live run"
        )
    if "data_use_decision" in cfg and not str(cfg.get("data_use_decision") or "").strip():
        problems.append(f"{name}: FLORES+ data-use decision pending (Raouf)")
    if name == "gemini_judge" and cfg.get("items") != GEMINI_ITEMS:
        problems.append(f"gemini_judge: items must stay '{GEMINI_ITEMS}' (FLORES+ never goes to Gemini; Raouf, 2026-12-08)")
    return problems


def items_for_judge(
    judge: JudgeClient, items: list[dict[str, Any]], team_items: Collection[tuple[str, str]]
) -> list[dict[str, Any]]:
    """Items one judge may see. Fails closed: a judge without flores_allowed True (Gemini) gets team diagnostics only,
    i.e. diag_/rev_ ids whose (source_zh, reference_tr) pair is in data/diagnostics/ (an id prefix alone is not trusted)."""
    if getattr(judge, "flores_allowed", False) is True:
        return items
    diagnostics = [i for i in items if is_diagnostic_id(i["id"])]
    stray = [str(i["id"]) for i in diagnostics if (i["source_zh"], i["reference_tr"]) not in team_items]
    if stray:
        die(
            f"Items {stray[:3]} have diagnostic ids but text that is not in data/diagnostics/; "
            f"refusing to send them to {judge.name} (FLORES+ never goes to Gemini)",
            exit_code=2,
        )
    return diagnostics


def human_label_lock_problem(labels_path: str | Path, lock_path: str | Path) -> str | None:
    """None when >= MIN_HUMAN_LABELS human labels exist and match their recorded sha256 lock."""
    labels, lock = Path(labels_path), Path(lock_path)
    if not labels.is_file() or not lock.is_file():
        return f"need {labels} and its sha256 lock {lock} before a full judge run"
    n = sum(1 for ln in labels.read_text(encoding="utf-8").splitlines() if ln.strip())
    if n < MIN_HUMAN_LABELS:
        return f"{labels} has {n} labels; need >= {MIN_HUMAN_LABELS} before a full judge run"
    if lock.read_text(encoding="utf-8").strip() != sha256_file(labels):
        return f"{labels} changed after it was locked ({lock}); labels must be final before judges run"
    return None


def build_anthropic_request(model: str, prompt: str, round_num: int) -> dict[str, Any]:
    """Messages.create kwargs for the Claude judge.

    No temperature/top_p/top_k: anthropic>=2 (API version 2026-10-21) rejects them, so Claude runs
    at default sampling; judge consistency is measured by the Round 1<->2 swap instead.
    """
    return {
        "model": model,
        "max_tokens": CLAUDE_MAX_TOKENS,
        "thinking": {"type": "disabled"},
        "output_config": {"format": {"type": "json_schema", "schema": judgment_json_schema(round_num)}},
        "messages": [{"role": "user", "content": prompt}],
    }


def extract_anthropic_text(msg: Any) -> str:
    """Return the text of a Claude reply; a refused or truncated reply is an error, never a verdict."""
    stop = getattr(msg, "stop_reason", None)
    if stop in ("refusal", "max_tokens"):
        raise ValueError(f"Claude judge stopped with stop_reason={stop!r}")
    return "".join(b.text for b in msg.content if getattr(b, "type", None) == "text")


def build_gemini_config(round_num: int) -> dict[str, Any]:
    """GenerateContentConfig kwargs: schema-constrained JSON, no sampling params (ignored on Gemini 3.x)."""
    return {"response_mime_type": "application/json", "response_json_schema": judgment_json_schema(round_num)}


class LiveOpenAICompatibleJudge:
    """NVIDIA NIM judge via OpenAI-compatible client (temperature=0; the only judge with a fixed temperature)."""

    flores_allowed = True  # live runs still wait for nim_judge.data_use_decision (BLOCKED.md item 3)

    def __init__(self, name: str, model: str, base_url: str, api_key_env: str = "NVIDIA_API_KEY") -> None:
        self.name = name
        self.model = model
        api_key = os.environ.get(api_key_env)
        if not api_key:
            die(f"Missing environment variable '{api_key_env}' for judge '{name}'.", exit_code=2)
        try:
            from openai import OpenAI  # type: ignore
        except ImportError:
            die("Package 'openai' is required for NVIDIA NIM judge.", exit_code=2)
        self.client = OpenAI(api_key=api_key, base_url=base_url, max_retries=SDK_MAX_RETRIES)

    def judge(self, prompt: str, round_num: int) -> str:
        resp = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
        )
        return str(resp.choices[0].message.content or "")


class LiveAnthropicJudge:
    """Claude judge via Anthropic SDK: default sampling, structured outputs (see build_anthropic_request)."""

    flores_allowed = True

    def __init__(self, name: str, model: str, api_key_env: str = "ANTHROPIC_API_KEY") -> None:
        self.name = name
        self.model = model
        api_key = os.environ.get(api_key_env)
        if not api_key:
            die(f"Missing environment variable '{api_key_env}' for judge '{name}'.", exit_code=2)
        try:
            import anthropic  # type: ignore
        except ImportError:
            die("Package 'anthropic' is required for Claude judge.", exit_code=2)
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=SDK_MAX_RETRIES)

    def judge(self, prompt: str, round_num: int) -> str:
        msg = self.client.messages.create(**build_anthropic_request(self.model, prompt, round_num))
        return extract_anthropic_text(msg)


class LiveGeminiJudge:
    """Gemini judge via google-genai SDK: schema-constrained JSON, default sampling (model id from configs/judges.yaml)."""

    # Raouf, 2026-12-08: no billed Gemini project, and FLORES+ text never goes to Gemini on any tier.
    # Deliberately not configurable: run_judge_rounds hands this judge team diagnostics only (items_for_judge).
    flores_allowed = False

    def __init__(self, name: str, model: str, api_key_env: str = "GEMINI_API_KEY") -> None:
        self.name = name
        self.model = model
        api_key = os.environ.get(api_key_env)
        if not api_key:
            die(f"Missing environment variable '{api_key_env}' for judge '{name}'.", exit_code=2)
        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore
        except ImportError:
            die("Package 'google-genai' is required for Gemini judge.", exit_code=2)
        retry = types.HttpRetryOptions(attempts=SDK_MAX_RETRIES)
        self.client = genai.Client(api_key=api_key, http_options=types.HttpOptions(retry_options=retry))
        self._types = types

    def judge(self, prompt: str, round_num: int) -> str:
        resp = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=self._types.GenerateContentConfig(**build_gemini_config(round_num)),
        )
        return str(resp.text or "")


def validate_judge_items(items: list[dict[str, Any]]) -> None:
    """Exit 2 naming the first item whose required field is not a non-empty string, or the first repeated id."""
    seen: dict[str, int] = {}
    for pos, item in enumerate(items, start=1):
        item_id = item.get("id")
        where = f"'{item_id}'" if isinstance(item_id, str) and item_id else f"#{pos}"
        for field in ITEM_FIELDS:
            value = item.get(field)
            if not isinstance(value, str) or not value:
                die(f"Judge input item {where}: field '{field}' must be a non-empty string", exit_code=2)
        if item_id in seen:
            die(f"Judge input has duplicate id '{item_id}' (items #{seen[item_id]} and #{pos})", exit_code=2)
        seen[item_id] = pos


def _check_max_attempts(value: object) -> int:
    if type(value) is not int or value < 1:  # bool is an int subclass: refused here too
        die(f"council.max_attempts must be an integer >= 1, got {value!r}", exit_code=2)
    return value


def max_attempts_from_config(cfg: dict[str, Any]) -> int:
    """council.max_attempts from the parsed configs/judges.yaml.

    DEFAULT_MAX_ATTEMPTS when the `council` section or its `max_attempts` key is absent, or the section is null.
    """
    council = cfg.get("council")
    if council is None:
        return DEFAULT_MAX_ATTEMPTS
    if not isinstance(council, dict):
        die(f"Judge config section 'council' must be a mapping, got {council!r}", exit_code=2)
    return _check_max_attempts(council.get("max_attempts", DEFAULT_MAX_ATTEMPTS))


def check_written_ids(rows: list[dict[str, Any]], given_ids: list[str], scope: str) -> None:
    """Exit 2 unless the rows carry exactly the given ids, each once (no missing, extra or repeated row)."""
    written = Counter(str(r["id"]) for r in rows)
    missing = sorted(set(given_ids) - written.keys())
    unexpected = sorted(written.keys() - set(given_ids))
    repeated = sorted(i for i, n in written.items() if n > 1)
    if missing or unexpected or repeated:
        die(
            f"{scope}: rows do not match the items given (missing {missing[:3]}, unexpected {unexpected[:3]}, "
            f"repeated {repeated[:3]})",
            exit_code=2,
        )


class JudgeCallFailed(Exception):
    """Every attempt of one stateless judge call failed; holds the last error."""


def _judge_with_retries(judge: JudgeClient, prompt: str, round_num: int, max_attempts: int) -> dict[str, Any]:
    """Send the same prompt up to max_attempts times; a reply that never parses is an error, never a verdict."""
    last_error = ""
    for _ in range(max_attempts):
        try:
            return parse_strict_json(judge.judge(prompt, round_num=round_num), round_num=round_num)
        except Exception as exc:  # invalid JSON, schema failure, or any client error: re-send the same prompt
            last_error = f"{type(exc).__name__}: {exc}"
    raise JudgeCallFailed(last_error)


def _round_prompt(item: dict[str, Any], round_num: int) -> str:
    # Round 1 & 3: A=DIRECT, B=PIVOT; Round 2: swapped (A=PIVOT, B=DIRECT)
    cand_a = item["pivot_tr"] if round_num == 2 else item["direct_tr"]
    cand_b = item["direct_tr"] if round_num == 2 else item["pivot_tr"]
    if round_num in (1, 2):
        return format_round1_prompt(item["source_zh"], cand_a, cand_b)
    return format_round3_prompt(item["source_zh"], item["reference_tr"], cand_a, cand_b)


def _stop_judge_round(
    run_dir: Path, judge_name: str, round_num: int, item_id: str, rows: list[dict[str, Any]], attempts: int, error: str
) -> NoReturn:
    """Keep the rows judged so far in this judge-round's partial file and exit 2 in one line."""
    partial = run_dir / _partial_name(round_num, judge_name)
    write_jsonl(partial, rows)
    die(
        f"Judge '{judge_name}' failed on item '{item_id}' in round {round_num} after {attempts} attempt(s): "
        f"{' '.join(error.split())}. Kept {len(rows)} judged row(s) in {partial.as_posix()}; every judge-round of "
        "this run stays a partial_* file and no verdict was recorded for this item",
        exit_code=2,
    )


def _partial_name(round_num: int, judge_name: str) -> str:
    return f"{PARTIAL_PREFIX}round{round_num}_{judge_name}.jsonl"


def _publish(partial: Path) -> str:
    """Rename a staged partial_round<n>_<judge>.jsonl to its final round<n>_<judge>.jsonl name."""
    final = partial.with_name(partial.name[len(PARTIAL_PREFIX):])
    partial.rename(final)
    return final.as_posix()


def _judge_round(
    judge: JudgeClient, judge_items: list[dict[str, Any]], round_num: int, max_attempts: int, run_dir: Path
) -> list[dict[str, Any]]:
    """One judge's rows for one round, one per item; stops the run cleanly when an item's call keeps failing."""
    mapping = {"A": "PIVOT", "B": "DIRECT"} if round_num == 2 else {"A": "DIRECT", "B": "PIVOT"}
    rows: list[dict[str, Any]] = []
    for item in judge_items:
        prompt = _round_prompt(item, round_num)
        try:
            parsed = _judge_with_retries(judge, prompt, round_num, max_attempts)
        except JudgeCallFailed as exc:
            _stop_judge_round(run_dir, judge.name, round_num, str(item["id"]), rows, max_attempts, str(exc))
        rows.append({
            **parsed,
            "id": str(item["id"]),
            "round": round_num,
            "judge": judge.name,
            "mapping": mapping,
            "prompt_sha256": sha256_text(prompt),  # hash only: prompts embed FLORES+ text
            "verdict_system": remap_verdict_to_system(parsed["verdict"], mapping),
        })
    return rows


def _votes_by_item(rows_by_judge: dict[str, list[dict[str, Any]]]) -> dict[str, dict[str, str]]:
    votes: dict[str, dict[str, str]] = {}
    for judge_name, rows in rows_by_judge.items():
        for row in rows:
            votes.setdefault(str(row["id"]), {})[judge_name] = str(row["verdict_system"])
    return votes


def _council_row(item_id: str, votes: dict[int, dict[str, dict[str, str]]], conflicts: set[str]) -> dict[str, Any]:
    r1, r2, r3 = (votes.get(rnd, {}).get(item_id, {}) for rnd in (1, 2, 3))
    c1, c2, c3 = (aggregate_council_round(list(v.values())) for v in (r1, r2, r3))
    return {
        "id": item_id,
        "stratum": "diagnostics" if is_diagnostic_id(item_id) else "devtest",
        "judges": list(dict.fromkeys([*r1, *r2, *r3])),
        "r1_votes": r1,
        "r2_votes": r2,
        "r3_votes": r3,
        "r1_council": c1,
        "r2_council": c2,
        "r3_council": c3,
        "final": aggregate_round1_round2(c1, c2),
        "source_ref_conflict_any": item_id in conflicts,
    }


def build_council_rows(
    items: list[dict[str, Any]], rows_by_round: dict[int, dict[str, list[dict[str, Any]]]]
) -> list[dict[str, Any]]:
    """One council verdict per input item, in input order (none dropped), from the judges that saw it.

    rows_by_round[round][judge] = that judge's round rows. FLORES+ items have no Gemini rows, so their panel is
    NIM + Claude and a 1-1 split is REVIEW; diagnostics take 2 of 3. Labels are system labels; no item text.
    """
    votes = {rnd: _votes_by_item(by_judge) for rnd, by_judge in rows_by_round.items()}
    conflicts = {
        str(r["id"]) for rows in rows_by_round.get(3, {}).values() for r in rows if r.get("source_ref_conflict") is True
    }
    return [_council_row(str(item["id"]), votes, conflicts) for item in items]


def _new_run_dir(output_dir: Path) -> Path:
    """A fresh dated run dir; an existing one is never reused, so no run overwrites another's files."""
    run_dir = output_dir / f"run_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    try:
        run_dir.mkdir(parents=True)
    except OSError as exc:
        reason = "a run started in the same second already uses it" if run_dir.is_dir() else exc.strerror or str(exc)
        die(f"Cannot create run dir {run_dir.as_posix()}: {reason}", exit_code=2)
    return run_dir


def run_judge_rounds(
    items: list[dict[str, Any]],
    judges: list[JudgeClient],
    output_dir: str | Path,
    rounds: tuple[int, ...] = (1, 2, 3),
    team_items: Collection[tuple[str, str]] = (),
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> dict[str, Any]:
    """Run stateless Rounds 1–3 across judges; write dated JSONLs (never overwrite) and council.jsonl.

    Each judge-round is written as partial_round<n>_<judge>.jsonl and renamed to round<n>_<judge>.jsonl only after
    every round succeeded and council.jsonl is written, so a stopped run leaves nothing 06_compute_kappa loads.
    team_items: (source_zh, reference_tr) of the committed team diagnostics; a judge without flores_allowed True
    sees only those. max_attempts: attempts per judge call before the run stops (exit 2).
    """
    validate_judge_items(items)
    attempts = _check_max_attempts(max_attempts)
    per_judge = {j.name: items_for_judge(j, items, team_items) for j in judges}
    run_dir = _new_run_dir(Path(output_dir))

    staged: list[Path] = []
    rows_by_round: dict[int, dict[str, list[dict[str, Any]]]] = {rnd: {} for rnd in rounds}
    for round_num in rounds:
        for judge in judges:
            judge_items = per_judge[judge.name]
            if not judge_items:
                continue
            rows = _judge_round(judge, judge_items, round_num, attempts, run_dir)
            partial = run_dir / _partial_name(round_num, judge.name)
            write_jsonl(partial, rows)  # written before the id check, so a stop there keeps the rows too
            check_written_ids(rows, [str(i["id"]) for i in judge_items], f"Round {round_num}, judge {judge.name}")
            staged.append(partial)
            rows_by_round[round_num][judge.name] = rows

    council_file = run_dir / COUNCIL_FILE
    write_jsonl(council_file, build_council_rows(items, rows_by_round))
    written_files = [_publish(partial) for partial in staged]
    withheld = {name: len(items) - len(sub) for name, sub in per_judge.items() if len(sub) < len(items)}
    return {
        "run_dir": str(run_dir.as_posix()),
        "files": written_files,
        "total_records": sum(len(rows) for by_judge in rows_by_round.values() for rows in by_judge.values()),
        "withheld_items": withheld,
        "council_file": council_file.as_posix(),
    }
