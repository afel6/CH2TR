"""Live judge-run readiness: every prerequisite as READY / BLOCKED / MISSING / INVALID, offline.

What it never does: make a network or judge call, print or store a secret (an API key is reported as present or
absent, never validated, so "present" does not mean the provider works), or read restricted text. The paired judge
input is checked by its text-free sidecar and its SHA-256 only; the human labels are counted, not shown.

Status meanings:
  READY    the requirement is met;
  BLOCKED  a human decision or action is outstanding (the `owner` says whose);
  MISSING  a required file is not on this machine;
  INVALID  a file or setting exists but is wrong (fix before anything else).
`required: False` rows (optional judges, the tr-zh run, the construct approval) are reported but do not stop a run.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

from ch2tr.judging.calibration import MIN_HUMAN_LABELS, TARGET_HUMAN_LABELS, calibration_summary, label_problems
from ch2tr.judging.council import GEMINI_ITEMS, live_authorization_blockers, live_judge_blockers
from ch2tr.judging.jev import jev_blockers
from ch2tr.judging.manifest import SYNTHETIC_BANNER, read_manifest
from ch2tr.judging.pairs import PairBuildError, judge_pair_from_config
from ch2tr.judging.provenance import DATED_DECISION, load_candidate_inventory
from ch2tr.schemas.validators import RUN_PROMPT_VERSIONS
from ch2tr.utils.hashing import read_jsonl, sha256_file

READY, BLOCKED, MISSING, INVALID = "READY", "BLOCKED", "MISSING", "INVALID"
EXPECTED_SPLITS = {"data/splits/dev_997.ids.jsonl": 997, "data/splits/devtest_1012.ids.jsonl": 1012,
                   "data/splits/test_300.ids.jsonl": 300}
TEST_300_STRATA = {"devtest": 250, "diagnostic": 50}
EXPECTED_DIAGNOSTICS = {"data/diagnostics/zh_tr_diagnostics.jsonl": 50,
                        "data/diagnostics/zh_tr_diagnostics_reverse.jsonl": 10}
PAIRED = {"zh-tr": "outputs/judgments/paired_test_300.jsonl", "tr-zh": "outputs/judgments/paired_reverse.jsonl"}
PAIRED_STRATA = {"zh-tr": {"devtest": 250, "diagnostics": 50}, "tr-zh": {"diagnostics": 10}}
REQUIRED_MODULES = {"yaml": "pyyaml", "numpy": "numpy", "matplotlib": "matplotlib", "openai": "openai (NIM client)",
                    "anthropic": "anthropic", "google.genai": "google-genai"}
KEY_ENVS = {"nim_judge": "NVIDIA_API_KEY", "claude_judge": "ANTHROPIC_API_KEY", "gemini_judge": "GEMINI_API_KEY"}


@dataclass
class Check:
    area: str
    requirement: str
    status: str
    detail: str
    owner: str = "-"
    required: bool = True


def _rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.name


def _git_ignored(root: Path, rel: str) -> bool | None:
    try:
        proc = subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", rel], capture_output=True,
                              timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return {0: True, 1: False}.get(proc.returncode)


def _installed(module: str) -> bool:
    """Whether `module` can be imported; a missing parent package (no `google` for `google.genai`) means no."""
    try:
        return importlib.util.find_spec(module) is not None
    except ModuleNotFoundError:
        return False


def _environment(root: Path) -> list[Check]:
    out = []
    ok = (3, 11) <= sys.version_info[:2] < (3, 13)
    out.append(Check("environment", "Python 3.11-3.12 (pyproject requires-python)", READY if ok else INVALID,
                     f"running {sys.version.split()[0]}", "Raouf"))
    missing = [pkg for mod, pkg in REQUIRED_MODULES.items() if not _installed(mod)]
    out.append(Check("environment", "judge and report dependencies installed", MISSING if missing else READY,
                     f"missing: {', '.join(missing)} (pip install -r requirements/dev.txt -r requirements/judges.txt)" if missing else ", ".join(REQUIRED_MODULES), "Raouf"))
    return out


def _committed_data(root: Path) -> list[Check]:
    out = []
    for rel, n in EXPECTED_SPLITS.items():
        path = root / rel
        if not path.is_file():
            out.append(Check("inputs", f"{rel} ({n} ids)", MISSING, "not found", "Almutesim"))
            continue
        rows = read_jsonl(path)
        ids = [r.get("id") for r in rows]
        good = len(rows) == n and len(set(ids)) == n
        if good and rel.endswith("test_300.ids.jsonl"):
            good = dict(Counter(r.get("split") for r in rows)) == TEST_300_STRATA
        out.append(Check("inputs", f"{rel} ({n} ids" + (", 250 devtest + 50 diagnostic)" if "test_300" in rel else ")"),
                         READY if good else INVALID, f"{len(rows)} rows, {len(set(ids))} unique ids", "Almutesim"))
    for rel, n in EXPECTED_DIAGNOSTICS.items():
        path = root / rel
        count = len(read_jsonl(path)) if path.is_file() else 0
        out.append(Check("inputs", f"{rel} ({n} team items)", READY if count == n else (MISSING if not count else INVALID),
                         f"{count} rows", "Rasit"))
    audit = root / "data/leakage_audit.json"
    cert = json.loads(audit.read_text(encoding="utf-8")).get("certificate") if audit.is_file() else None
    out.append(Check("inputs", "leakage audit certificate ZERO_OVERLAP_VERIFIED (protocol section 3)",
                     READY if cert == "ZERO_OVERLAP_VERIFIED" else (MISSING if cert is None else BLOCKED),
                     f"certificate: {cert}", "Almutesim"))
    return out


def _paired_input(root: Path, cfg: dict[str, Any], direction: str) -> list[Check]:
    required = direction == "zh-tr"
    area = f"inputs ({direction})"
    out = []
    try:
        pair = judge_pair_from_config(cfg, direction)
        out.append(Check(area, "approved judge system pair recorded (judge_pair)", READY,
                         f"{pair['direct']} vs {pair['pivot']}, num_beams {pair['num_beams']}", "Raouf", required))
    except PairBuildError:
        pair = None
        out.append(Check(area, "approved judge system pair recorded (judge_pair)", BLOCKED,
                         "protocol lists 5 systems but names no judged pair; record judge_pair."
                         f"{direction}.direct/pivot/decision", "Raouf", required))
    paired = root / PAIRED[direction]
    sidecar = paired.with_name(paired.stem + ".pairs.json")
    if not paired.is_file() or not sidecar.is_file():
        out.append(Check(area, f"{PAIRED[direction]} + .pairs.json (build_judge_pairs.py)", MISSING,
                         "not built yet (needs the approved translation runs"
                         + (" and the authorized data/raw/test_300.jsonl handoff)" if direction == "zh-tr" else ")"),
                         "Omar + Almutesim (inputs), Raouf (build)", required))
        return out
    side = json.loads(sidecar.read_text(encoding="utf-8"))
    problems = []
    if side.get("output_sha256") != sha256_file(paired):
        problems.append("paired file changed after it was built (sha256 differs from the sidecar)")
    if side.get("synthetic") is not False:
        problems.append("built from mock/synthetic translation runs")
    if side.get("strata") != PAIRED_STRATA[direction]:
        problems.append(f"strata {side.get('strata')}, expected {PAIRED_STRATA[direction]}")
    if direction == "zh-tr" and side.get("expected_ids_sha256") != sha256_file(root / "data/splits/test_300.ids.jsonl"):
        problems.append("not checked against the committed test_300 ids/hashes")
    if pair and side.get("judge_pair") and any(side["judge_pair"].get(k) != pair[k] for k in ("direct", "pivot")):
        problems.append("built for a different system pair than the recorded judge_pair")
    out.append(Check(area, f"{PAIRED[direction]} matches its sidecar, sample size and pair",
                     INVALID if problems else READY,
                     "; ".join(problems) or f"{side.get('n_items')} items {side.get('strata')}, "
                     f"identical candidates {side.get('identical_candidates')}", "Raouf", required))
    return out


def _candidate_inventory(root: Path) -> list[Check]:
    """Gemini judges team diagnostics only, and only candidates traced to completed non-mock diagnostics runs."""
    side_path = root / "outputs/judgments/paired_test_300.pairs.json"
    if not side_path.is_file():
        return [Check("inputs (zh-tr)", "diagnostics run manifests for the Gemini candidate inventory", MISSING,
                      "build the paired input first; its sidecar lists the runs", "Omar")]
    side = json.loads(side_path.read_text(encoding="utf-8"))
    manifests = [r["manifest"] for r in side.get("direct_runs", []) + side.get("pivot_runs", [])
                 if str(r.get("input_file", "")).startswith("data/diagnostics/")]
    if not manifests:
        return [Check("inputs (zh-tr)", "diagnostics run manifests for the Gemini candidate inventory", MISSING,
                      "the paired input lists no diagnostics run", "Omar")]
    try:
        inventory = load_candidate_inventory(manifests, root)
    except (OSError, ValueError, KeyError) as exc:
        return [Check("inputs (zh-tr)", "diagnostics run manifests for the Gemini candidate inventory", INVALID,
                      str(exc)[:200], "Omar")]
    return [Check("inputs (zh-tr)", "diagnostics run manifests for the Gemini candidate inventory", READY,
                  f"{len(manifests)} manifest(s), {len(inventory)} ids; pass them to 05 --candidate-manifests", "Omar")]


def _human_labels(root: Path, cfg: dict[str, Any], labels: Path, lock: Path) -> list[Check]:
    cal = cfg.get("calibration") or {}
    minimum = cal.get("min_human_labels", MIN_HUMAN_LABELS)
    target = cal.get("target_human_labels", TARGET_HUMAN_LABELS)
    out = []
    if type(minimum) is not int or type(target) is not int or not 1 <= minimum <= target:
        return [Check("human labels", "calibration thresholds", INVALID, f"min {minimum!r}, target {target!r}",
                      "Mohamed")]
    if not labels.is_file() or not lock.is_file():
        which = labels if not labels.is_file() else lock
        out.append(Check("human labels", f">= {minimum} blind labels exported and hash-locked (target {target})",
                         MISSING, f"{_rel(which, root)} not found (PR #8 export after Rasit annotates)",
                         "Rasit (annotate) + Mohamed (build-key/export)"))
    else:
        ids = {str(r["id"]) for r in read_jsonl(root / "data/splits/test_300.ids.jsonl")}
        problems = label_problems(labels, lock, minimum, target, ids)
        if problems:
            status = BLOCKED if any("need at least" in p for p in problems) and len(problems) == 1 else INVALID
            out.append(Check("human labels", f">= {minimum} blind labels exported and hash-locked (target {target})",
                             status, "; ".join(problems[:3]), "Rasit + Mohamed"))
        else:
            s = calibration_summary(read_jsonl(labels), minimum, target)
            out.append(Check("human labels", f">= {minimum} blind labels exported and hash-locked (target {target})",
                             READY, f"{s['completed']}/{target} completed ({s['decided']} decided, {s['review']} "
                             f"REVIEW); coverage {s['coverage_of_target']:.0%}"
                             + (f"; limits: {'; '.join(s['limitations'])}" if s["limitations"] else ""),
                             "Rasit + Mohamed"))
    approval = str(cal.get("professor_approval") or "").strip()
    out.append(Check("human labels", "construct approved (blind monolingual Turkish labels are not bilingual calibration)",
                     READY if approval else BLOCKED,
                     "recorded" if approval else "not recorded: reports call human agreement a sanity check only",
                     "Professor (via Raouf)", required=False))
    return out


def _providers(cfg: dict[str, Any]) -> list[Check]:
    judges = cfg.get("judges") or {}
    out = []
    for name in ("nim_judge", "claude_judge", "gemini_judge"):
        jcfg = judges.get(name)
        if not isinstance(jcfg, dict):
            out.append(Check("providers", f"{name} configured", INVALID, "missing from judges", "Raouf"))
            continue
        problems = live_judge_blockers(name, jcfg) + live_authorization_blockers(name, jcfg)
        if name == "gemini_judge" and jcfg.get("items") != GEMINI_ITEMS:
            problems.append("items must stay team_diagnostics_only")
        out.append(Check("providers", f"{name}: model {jcfg.get('model')!r}, decisions recorded",
                         BLOCKED if problems else READY, "; ".join(dict.fromkeys(problems)) or
                         f"access_tier {jcfg.get('access_tier')!r}; data-use decision recorded", "Raouf"))
        env = str(jcfg.get("api_key_env") or KEY_ENVS[name])
        present = bool(os.environ.get(env))
        out.append(Check("providers", f"{name}: {env} present in the environment / .env",
                         READY if present else MISSING,
                         "present (not validated: no call is made, so this does not prove the provider works)"
                         if present else "absent on this machine", "Raouf"))
    jev = judges.get("jev_judge")
    jb = jev_blockers(jev)
    disabled = not jev or jev.get("enabled") is not True
    out.append(Check("providers", "jev_judge (optional, supplementary, <= $5)", BLOCKED if jb else READY,
                     "disabled; no official API contract recorded" if disabled else "; ".join(jb) or "recorded",
                     "Raouf", required=False))
    return out


def _prompt(cfg: dict[str, Any]) -> list[Check]:
    version = cfg.get("prompt_version", "v1")
    if version not in RUN_PROMPT_VERSIONS:
        return [Check("config", "prompt_version", INVALID, f"{version!r} is not one of {list(RUN_PROMPT_VERSIONS)}",
                      "Raouf")]
    if version == "v1":
        return [Check("config", "approved prompt version", READY, "v1 (frozen PROTOCOL v1.1 text); zh-tr only",
                      "Raouf")]
    if version in ("v1-batch", "v1-batch-terse"):
        return [Check("config", "approved prompt version", READY, f"{version} (the v1 text inside a batch wrapper, "
                      "several items per call; not the frozen per-item text); zh-tr only", "Raouf")]
    ok = bool(DATED_DECISION.search(str(cfg.get("prompt_v2_approval") or "")))
    return [Check("config", "approved prompt version", READY if ok else BLOCKED,
                  "v2 approved" if ok else "v2 selected but prompt_v2_approval not recorded (or set prompt_version: v1)",
                  "Raouf")]


def _config(cfg: dict[str, Any]) -> list[Check]:
    council = cfg.get("council") or {}
    attempts = council.get("max_attempts", 3)
    good = type(attempts) is int and attempts >= 1 and council.get("strict_json") is True \
        and council.get("zero_dropped_rows") is True
    return [Check("config", "council settings (strict JSON, zero dropped rows, max_attempts >= 1)",
                  READY if good else INVALID, f"max_attempts {attempts!r}", "Mohamed")]


def _outputs(root: Path) -> list[Check]:
    out = []
    ignored = _git_ignored(root, "outputs/judgments/x.jsonl")
    out.append(Check("outputs", "outputs/judgments/ is git-ignored (raw rows and rationales stay local)",
                     READY if ignored else (INVALID if ignored is False else BLOCKED),
                     "ignored" if ignored else "git could not confirm", "Mohamed"))
    mock_hits = []
    for folder in ("results", "figures"):
        for path in (root / folder).rglob("*") if (root / folder).is_dir() else []:
            if path.is_file() and ("MOCK" in path.name or (path.suffix in (".json", ".csv") and
                                   SYNTHETIC_BANNER in path.read_text(encoding="utf-8", errors="replace"))):
                mock_hits.append(path.relative_to(root).as_posix())
    out.append(Check("outputs", "no mock/synthetic output under results/ or figures/", INVALID if mock_hits else READY,
                     f"found {mock_hits[:3]}" if mock_hits else "clean", "Mohamed"))
    runs = sorted((root / "outputs/judgments").glob("run_*")) if (root / "outputs/judgments").is_dir() else []
    incomplete = [r.name for r in runs if (m := read_manifest(r)) is not None and m.get("mode") == "live"
                  and m.get("status") != "complete"]
    out.append(Check("outputs", "no unfinished live run left behind", BLOCKED if incomplete else READY,
                     f"resume with 05 --resume outputs/judgments/{incomplete[0]}" if incomplete
                     else f"{len(runs)} run dir(s), none incomplete", "Raouf", required=False))
    return out


def readiness(root: Path, config: Path, labels: Path, lock: Path) -> list[Check]:
    try:
        cfg = yaml.safe_load(config.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        return [Check("config", f"{_rel(config, root)} parses", INVALID, type(exc).__name__, "Mohamed")]
    checks = _environment(root) + [Check("config", f"{_rel(config, root)} parses", READY, "ok", "Mohamed")]
    checks += _config(cfg) + _prompt(cfg) + _committed_data(root)
    checks += _paired_input(root, cfg, "zh-tr") + _candidate_inventory(root) + _paired_input(root, cfg, "tr-zh")
    checks += _human_labels(root, cfg, labels, lock) + _providers(cfg) + _outputs(root)
    return checks


def as_json(checks: list[Check]) -> dict[str, Any]:
    blocking = [c for c in checks if c.required and c.status != READY]
    return {"ready_for_full_live_run": not blocking, "n_blocking": len(blocking),
            "checks": [asdict(c) for c in checks]}
