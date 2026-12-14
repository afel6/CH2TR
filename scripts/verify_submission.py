#!/usr/bin/env python3
"""Standalone standard-library-only verifier for CH2TR.

Checks:
1. Required scaffold & frozen protocol files exist.
2. Frozen configs/evaluation/metrics.json is valid JSON with mandatory zh tokenizer & bootstrap n=3000.
3. No forbidden/invented model IDs or FLORES+ zho_Hans dataset-load bugs in code/configs.
4. Diagnostics files are valid JSONL with required counts (50 primary, 10 reverse) and unique IDs.
5. data/leakage_audit.json reports 0 overlaps (certificate PENDING allowed at --stage scaffold; --stage final needs
   ZERO_OVERLAP_VERIFIED from a 1.1 audit that compared dev, devtest and both diagnostic sets, plus
   split_manifest.json), and split_manifest.json (if present) is disjoint.
6. SHA-256 of every file listed in results/handoff_manifest.json (if present; at --stage final it must exist and list
   at least one file), and of every file in results/addendum_manifest.json (post-deadline additions; if present).
7. evals/human_blind_template.csv is the blank template (100 rows, only slot_id/split_group filled).
8. git tracks nothing under private/ or named *blind_key* (skipped when git or a work tree is unavailable).

Exits 0 on pass, exits 2 with one clean error line (no traceback) on failure.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GIT_TIMEOUT_SECONDS = 60
TEMPLATE_KEY_COLUMNS = ("slot_id", "split_group")

REQUIRED_PATHS = [
    "README.md",
    "SUBMISSION.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "NOTICE",
    ".gitattributes",
    ".gitignore",
    "pyproject.toml",
    "requirements.txt",
    "requirements/dev.txt",
    "requirements/gpu.txt",
    "configs/models.yaml",
    "configs/judges.yaml",
    "configs/datasets/flores_zh_tr.json",
    "configs/evaluation/metrics.json",
    "experiments/PROTOCOL.md",
    "data/diagnostics/zh_tr_diagnostics.jsonl",
    "data/diagnostics/zh_tr_diagnostics_reverse.jsonl",
    "data/leakage_audit.json",
    "analysis/mqm_error_table.md",
    "analysis/six_contrast_cases.md",
    "presentation/SLIDE_OUTLINE.md",
    "evals/human_blind_template.csv",
]

FORBIDDEN_PATTERNS = [
    (re.compile(r"opus-mt-zh-tr"), "Forbidden non-existent model ID 'opus-mt-zh-tr'"),
    (re.compile(r"opus-mt-tr-zh"), "Forbidden non-existent model ID 'opus-mt-tr-zh'"),
    (re.compile(r"gemini-2\.0-flash"), "Forbidden stale model 'gemini-2.0-flash'"),
    (
        re.compile(r"load_dataset\([^\n]*flores_plus[^\n]*zho_Hans"),
        "FLORES+ load_dataset must use 'cmn_Hans', NOT 'zho_Hans'",
    ),
]


def fail(message: str) -> None:
    print(f"VERIFY FAILED: {message}", file=sys.stderr)
    raise SystemExit(2)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def check_required_files() -> None:
    missing = [p for p in REQUIRED_PATHS if not (ROOT / p).exists()]
    if missing:
        fail(f"Missing required files: {', '.join(missing[:5])}" + (f" (+{len(missing)-5} more)" if len(missing) > 5 else ""))


def check_frozen_protocol() -> None:
    metrics_path = ROOT / "configs/evaluation/metrics.json"
    try:
        cfg = json.loads(metrics_path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"Invalid JSON in configs/evaluation/metrics.json: {exc}")
    if cfg.get("sacrebleu", {}).get("zh_target_tokenize") != "zh":
        fail("configs/evaluation/metrics.json must enforce zh_target_tokenize='zh'")
    if cfg.get("bootstrap", {}).get("paired_bs_n") != 3000:
        fail("configs/evaluation/metrics.json must enforce bootstrap.paired_bs_n=3000")

    ds_path = ROOT / "configs/datasets/flores_zh_tr.json"
    try:
        dsc = json.loads(ds_path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"Invalid JSON in configs/datasets/flores_zh_tr.json: {exc}")
    if dsc.get("configs", {}).get("zh") != "cmn_Hans":
        fail("configs/datasets/flores_zh_tr.json must set configs.zh='cmn_Hans'")


def check_forbidden_patterns() -> None:
    scan_roots = [ROOT / "src", ROOT / "scripts", ROOT / "configs"]
    for base in scan_roots:
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file() or path.suffix not in (".py", ".yaml", ".yml", ".json"):
                continue
            if path.resolve() == Path(__file__).resolve():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for pattern, reason in FORBIDDEN_PATTERNS:
                if pattern.search(text):
                    fail(f"{reason} found in {path.relative_to(ROOT).as_posix()}")


def check_diagnostics() -> None:
    checks = [
        ("data/diagnostics/zh_tr_diagnostics.jsonl", 50),
        ("data/diagnostics/zh_tr_diagnostics_reverse.jsonl", 10),
    ]
    for rel, expected_n in checks:
        p = ROOT / rel
        lines = [ln.strip() for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if len(lines) != expected_n:
            fail(f"{rel} has {len(lines)} records, expected {expected_n}")
        seen: set[str] = set()
        for idx, ln in enumerate(lines, start=1):
            try:
                rec = json.loads(ln)
            except json.JSONDecodeError as exc:
                fail(f"Invalid JSON on line {idx} of {rel}: {exc}")
            rid = rec.get("id")
            if not rid or rid in seen:
                fail(f"Missing or duplicate id on line {idx} of {rel}")
            seen.add(rid)


def check_leakage_and_splits(stage: str = "scaffold") -> None:
    audit_path = ROOT / "data/leakage_audit.json"
    try:
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"Invalid JSON in data/leakage_audit.json: {exc}")
    if audit.get("overlaps_found") != 0:
        fail(f"data/leakage_audit.json reports {audit.get('overlaps_found')} overlaps (must be 0)")
    cert = audit.get("certificate")
    if cert not in ("PENDING", "ZERO_OVERLAP_VERIFIED"):
        fail(f"data/leakage_audit.json certificate is {cert!r}")
    if cert == "ZERO_OVERLAP_VERIFIED" and not audit.get("counts_checked", {}).get("train_or_val"):
        fail("data/leakage_audit.json claims ZERO_OVERLAP_VERIFIED but compared no dev texts (train_or_val == 0)")
    if stage == "final":
        if cert != "ZERO_OVERLAP_VERIFIED":
            fail(f"--stage final needs a ZERO_OVERLAP_VERIFIED audit from scripts/01_prepare_flores.py, found {cert!r}")
        if audit.get("audit_version") != "1.1":
            fail(f"--stage final needs a 1.1 leakage audit (all four sets), found version {audit.get('audit_version')!r}")
        counts = audit.get("counts_checked", {})
        unchecked = [k for k in ("train_or_val", "devtest", "diagnostics_primary", "diagnostics_reverse") if not counts.get(k)]
        if unchecked:
            fail(f"--stage final: the leakage audit compared no texts from {', '.join(unchecked)}")

    manifest_path = ROOT / "data/splits/split_manifest.json"
    if manifest_path.exists():
        m = json.loads(manifest_path.read_text(encoding="utf-8"))
        dev_ids = set(m.get("dev_ids", []))
        devtest_ids = set(m.get("devtest_ids", []))
        if dev_ids & devtest_ids:
            fail(f"Split manifest has {len(dev_ids & devtest_ids)} overlapping IDs between dev and devtest")
    elif stage == "final":
        fail("--stage final needs data/splits/split_manifest.json from scripts/01_prepare_flores.py")


def check_handoff_manifest(stage: str = "scaffold") -> str:
    handoff_path = ROOT / "results/handoff_manifest.json"
    if not handoff_path.exists():
        if stage == "final":
            fail("--stage final needs results/handoff_manifest.json")
        return "no results yet (scaffold verified)"
    try:
        manifest = json.loads(handoff_path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"Invalid JSON in results/handoff_manifest.json: {exc}")
    files = manifest.get("files", {})
    if stage == "final" and not files:
        fail("--stage final needs a handoff manifest that lists at least one results file")
    _verify_listed("Handoff", files)
    return f"verified {len(files)} handoff file(s)"


def _verify_listed(kind: str, files: dict[str, str]) -> None:
    for rel_path, expected_sha in files.items():
        fp = ROOT / rel_path
        if not fp.exists():
            fail(f"{kind} manifest file missing: {rel_path}")
        actual = sha256_file(fp)
        if actual != expected_sha:
            fail(f"SHA-256 mismatch for {rel_path}: expected {expected_sha}, got {actual}")


def check_addendum_manifest() -> str:
    """Post-deadline additions (not in tag submission-2026-12-14), hash-locked apart from the handoff files."""
    path = ROOT / "results/addendum_manifest.json"
    if not path.exists():
        return ""
    try:
        files = json.loads(path.read_text(encoding="utf-8")).get("files", {})
    except Exception as exc:
        fail(f"Invalid JSON in results/addendum_manifest.json: {exc}")
    _verify_listed("Addendum", files)
    return f"; verified {len(files)} post-deadline addendum file(s)"


def check_human_template() -> None:
    import csv

    p = ROOT / "evals/human_blind_template.csv"
    with p.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 100:
        fail(f"evals/human_blind_template.csv has {len(rows)} rows, expected 100 (60 devtest + 40 diagnostic)")
    dev_n = sum(1 for r in rows if r.get("split_group") == "devtest_60")
    diag_n = sum(1 for r in rows if r.get("split_group") == "diagnostic_40")
    if dev_n != 60 or diag_n != 40:
        fail(f"evals/human_blind_template.csv split_group counts invalid: devtest_60={dev_n}, diagnostic_40={diag_n}")
    for r in rows:
        if any(extra and extra.strip() for extra in r.get(None) or []):
            fail(f"evals/human_blind_template.csv slot {r.get('slot_id')!r} has a value beyond the header columns")
        for col, value in r.items():
            if col is not None and col not in TEMPLATE_KEY_COLUMNS and value and value.strip():
                fail(f"evals/human_blind_template.csv must stay blank: slot {r.get('slot_id')!r} has a value in column {col!r}")


def _run_git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, timeout=GIT_TIMEOUT_SECONDS, check=False)


def check_no_tracked_private() -> None:
    try:
        probe = _run_git("rev-parse", "--is-inside-work-tree")
    except OSError:
        return  # git is not available: skip
    except subprocess.TimeoutExpired:
        fail(f"git rev-parse timed out after {GIT_TIMEOUT_SECONDS} s")
    if probe.returncode != 0 or probe.stdout.decode("utf-8", errors="replace").strip() != "true":
        return  # not a git work tree: skip
    try:
        listing = _run_git("ls-files", "-z")
    except OSError as exc:
        fail(f"git ls-files could not run: {exc}")
    except subprocess.TimeoutExpired:
        fail(f"git ls-files timed out after {GIT_TIMEOUT_SECONDS} s")
    if listing.returncode != 0:
        fail(f"git ls-files failed with exit code {listing.returncode}")
    for raw in listing.stdout.split(b"\0"):
        path = raw.decode("utf-8", errors="replace")
        if path.startswith("private/") or "blind_key" in path:
            fail(f"git tracks a private file (key or annotation CSV must never be committed): {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify the CH2TR repository (stdlib only).")
    parser.add_argument("--stage", choices=["scaffold", "final"], default="scaffold")
    stage = parser.parse_args().stage
    check_required_files()
    check_frozen_protocol()
    check_forbidden_patterns()
    check_diagnostics()
    check_human_template()
    check_no_tracked_private()
    check_leakage_and_splits(stage)
    handoff_status = check_handoff_manifest(stage) + check_addendum_manifest()
    print(f"CH2TR verify_submission OK ({handoff_status})")


if __name__ == "__main__":
    main()
