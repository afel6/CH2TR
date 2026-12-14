#!/usr/bin/env python3
"""Exploratory blinded third judge: render the NIM judge's batch prompts to files, then collect replies into a run.

render: one batch_NN.txt per chunk, holding the first call 05_run_judges.py makes for that chunk in one round with
prompt version v1-batch-terse (items in input order, chunks of --batch-size): the system and user text of the judge
request between fixed delimiter lines; plus batches.json (ids and prompt hash per batch, round, mapping, input hash).
collect: parses each response_NN.txt with the judge runner's own batch parser and writes the rows in the runner's
schema to round<r>_<judge>.jsonl when every id has a valid row, else to partial_round<r>_<judge>.jsonl, plus
run_manifest.json; 06c_inter_judge_kappa.py reads a complete result (round<r>_<judge>.jsonl) as a judge run. A
missing or unusable reply is counted per id, never guessed and never asked again. Batch files hold the judged texts: keep them under outputs/judgments/ (gitignored). Both
commands print counts and hashes only.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from ch2tr.judging.council import (
    LiveOpenAICompatibleJudge,
    _batch_reply,  # the runner's v1-batch reply parser
    _partial_name,  # partial_round<r>_<judge>.jsonl
    _publish,  # partial_* -> round<r>_<judge>.jsonl
    _record_row,  # the runner's row builder (row schema of 05)
    _round_prompt,  # one item's v1 prompt, as the runner builds it
    _Run,  # counters _record_row updates
    build_anthropic_request,
    items_for_judge,
    round_mapping,
    validate_judge_items,
)
from ch2tr.judging.manifest import atomic_write_json, utc_now
from ch2tr.judging.parsing import JudgeReplyError
from ch2tr.judging.prompts import TERSE_BATCH_VERSION, build_batch_prompt
from ch2tr.utils.hashing import read_jsonl, sha256_file, sha256_text
from ch2tr.utils.logging import die

DIRECTION = "zh-tr"  # the v1 batch prompts are zh->tr only
ROUNDS = (1, 2, 3)
MAX_BATCH_SIZE = 20  # the --batch-size bound of 05_run_judges.py
SYSTEM_LINE, USER_LINE, END_LINE = "=====SYSTEM=====", "=====USER=====", "=====END====="
BATCHES_FILE = "batches.json"
MANIFEST_FILE = "run_manifest.json"
BATCH_FILE_PATTERN = re.compile(r"batch_(\d+)\.txt")
MIN_NUMBER_WIDTH = 2  # batch_01.txt
ATTEMPTS = 1  # one reply per batch, never asked again
MODE = "blind-subagent"
NO_RESPONSE = "no_response"
NOT_UTF8 = "not_utf8"
BLINDING_NOTE = (
    "Exploratory third judge (chosen post hoc): Claude Code subagents, each given only one rendered batch file; "
    "temperature not controllable; same model family as the coding assistant."
)
# items_for_judge passes every item to a judge allowed FLORES+ text, as it does for the NIM judge
NIM_JUDGE = SimpleNamespace(name="nim_judge", flores_allowed=LiveOpenAICompatibleJudge.flores_allowed)


def batch_text(system: str, user: str) -> str:
    """A rendered batch file: the system and user text between the fixed delimiter lines."""
    return f"{SYSTEM_LINE}\n{system}\n{USER_LINE}\n{user}\n{END_LINE}\n"


def split_batch_text(text: str) -> tuple[str, str]:
    """(system, user) of a rendered batch file; ValueError when its delimiter lines are not in place."""
    head, tail = f"{SYSTEM_LINE}\n", f"\n{END_LINE}\n"
    if not text.startswith(head) or not text.endswith(tail):
        raise ValueError("not a rendered batch file")
    system, sep, user = text[len(head):-len(tail)].partition(f"\n{USER_LINE}\n")
    if not sep:
        raise ValueError("not a rendered batch file")
    return system, user


def request_texts(prompt: str, round_num: int) -> tuple[str, str]:
    """System and user text of the judge request for one prompt (the request's output schema is not text)."""
    request = build_anthropic_request("", prompt, round_num)
    return request.get("system", ""), request["messages"][0]["content"]


def plan_batches(items: list[dict[str, Any]], round_num: int, batch_size: int) -> list[tuple[list[str], str]]:
    """(ids, prompt) of the first call 05_run_judges.py makes for each chunk of one round: items in input order,
    chunks of batch_size."""
    judge_items = items_for_judge(NIM_JUDGE, items, (), DIRECTION)
    batches = []
    for start in range(0, len(judge_items), batch_size):
        chunk = judge_items[start:start + batch_size]
        ids = [str(item["id"]) for item in chunk]
        entries = [(i, _round_prompt(item, round_num, "v1", DIRECTION)) for i, item in zip(ids, chunk, strict=True)]
        batches.append((ids, build_batch_prompt(round_num, entries, terse=True)))
    return batches


def _refuse_used_dir(path: Path, flag: str) -> None:
    try:
        used = path.exists() and (not path.is_dir() or any(path.iterdir()))
    except OSError as exc:
        die(f"Cannot list {flag} {path.name}: {type(exc).__name__}", exit_code=2)
    if used:
        die(f"{flag} {path.name} already holds files; give a new or empty directory", exit_code=2)


def _read_items(input_path: Path) -> tuple[list[dict[str, Any]], str]:
    """The validated judge items and the sha256 of the input file's bytes."""
    try:
        items, input_sha256 = read_jsonl(input_path), sha256_file(input_path)
    except OSError as exc:
        die(f"Cannot read judge input {input_path.name}: {type(exc).__name__}", exit_code=2)
    except ValueError:  # a line that is not a JSON object, or bytes that are not UTF-8
        die(f"Judge input {input_path.name} is not valid JSONL", exit_code=2)
    if not items:
        die(f"No judge items found in {input_path.name}", exit_code=2)
    validate_judge_items(items, DIRECTION, TERSE_BATCH_VERSION)
    return items, input_sha256


def render(args: argparse.Namespace) -> None:
    if not 1 <= args.batch_size <= MAX_BATCH_SIZE:
        die(f"--batch-size must be between 1 and {MAX_BATCH_SIZE}, got {args.batch_size}", exit_code=2)
    out_dir, input_path = Path(args.out_dir), Path(args.input)
    _refuse_used_dir(out_dir, "--out-dir")
    items, input_sha256 = _read_items(input_path)
    batches = plan_batches(items, args.round, args.batch_size)
    width = max(MIN_NUMBER_WIDTH, len(str(len(batches))))
    records = []
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        for number, (ids, prompt) in enumerate(batches, start=1):
            system, user = request_texts(prompt, args.round)
            name = f"batch_{number:0{width}d}.txt"
            (out_dir / name).write_bytes(batch_text(system, user).encode("utf-8"))
            records.append({"file": name, "ids": ids, "prompt_sha256": sha256_text(user)})
        plan = {"round": args.round, "mapping": round_mapping(args.round), "prompt_version": args.prompt_version,
                "batch_size": args.batch_size, "input_sha256": input_sha256, "n_items": len(items),
                "batches": records}
        atomic_write_json(out_dir / BATCHES_FILE, plan)
    except OSError as exc:
        die(f"Cannot write the batch files in {out_dir.name}: {type(exc).__name__}", exit_code=2)
    print(f"Rendered {len(records)} batch file(s), {len(items)} item(s), round {args.round}, batch size "
          f"{args.batch_size}, input_sha256={plan['input_sha256']}")
    for record in records:
        print(f"{record['file']}: {len(record['ids'])} item(s) prompt_sha256={record['prompt_sha256']}")


def _valid_batch(batch: Any) -> bool:
    return (isinstance(batch, dict) and isinstance(batch.get("file"), str) and BATCH_FILE_PATTERN.fullmatch(batch["file"])
            is not None and isinstance(batch.get("ids"), list) and all(isinstance(i, str) for i in batch["ids"]))


def _read_plan(batches_dir: Path) -> dict[str, Any]:
    try:
        plan = json.loads((batches_dir / BATCHES_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        die(f"Cannot read {BATCHES_FILE} in {batches_dir.name}: {type(exc).__name__}", exit_code=2)
    if not (isinstance(plan, dict) and plan.get("round") in ROUNDS and plan.get("prompt_version") == TERSE_BATCH_VERSION
            and type(plan.get("batch_size")) is int and isinstance(plan.get("batches"), list)
            and all(_valid_batch(b) for b in plan["batches"])):
        die(f"{BATCHES_FILE} in {batches_dir.name} is not a rendered batch plan", exit_code=2)
    return plan


def _user_text(path: Path) -> str:
    try:
        return split_batch_text(path.read_bytes().decode("utf-8"))[1]
    except (OSError, ValueError) as exc:  # UnicodeDecodeError is a ValueError
        die(f"Cannot read rendered batch {path.name}: {type(exc).__name__}", exit_code=2)


def parse_response(path: Path, ids: list[str], round_num: int) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """Valid item objects by id, and a failure code for every other id of the batch (a whole reply refused, or a
    missing or non-UTF-8 reply file, fails each of its ids)."""
    if not path.is_file():
        return {}, dict.fromkeys(ids, NO_RESPONSE)
    try:
        return _batch_reply(path.read_bytes().decode("utf-8"), ids, round_num, TERSE_BATCH_VERSION)
    except UnicodeDecodeError:
        return {}, dict.fromkeys(ids, NOT_UTF8)
    except JudgeReplyError as exc:
        return {}, dict.fromkeys(ids, exc.code)
    except OSError as exc:
        die(f"Cannot read reply {path.name}: {type(exc).__name__}", exit_code=2)


def _collect_rows(
    args: argparse.Namespace, plan: dict[str, Any], prompts: list[str], out_dir: Path
) -> tuple[Counter, Counter, Path]:
    """Checkpoint a row per valid id to the partial file; return verdict counts, failure-code counts, the file."""
    round_num = plan["round"]
    judge = SimpleNamespace(name=args.judge, model=args.model)
    run = _Run(out_dir, {"completed_counts": {}, "retry_counts": {}})
    partial = out_dir / _partial_name(round_num, args.judge)
    partial.touch()
    verdicts: Counter = Counter()
    missing: Counter = Counter()
    for batch, prompt in zip(plan["batches"], prompts, strict=True):
        response = Path(args.responses_dir) / batch["file"].replace("batch_", "response_", 1)
        good, bad = parse_response(response, batch["ids"], round_num)
        for item_id in batch["ids"]:
            if item_id not in good:
                missing[bad[item_id]] += 1
                continue
            row = _record_row(run, judge, {"id": item_id}, prompt, good[item_id], ATTEMPTS, round_num,
                              TERSE_BATCH_VERSION, DIRECTION, partial, len(batch["ids"]), [])
            verdicts[row["verdict"]] += 1
    return verdicts, missing, partial


def collect(args: argparse.Namespace) -> None:
    created = utc_now()
    out_dir = Path(args.out_run_dir)
    _refuse_used_dir(out_dir, "--out-run-dir")
    batches_dir = Path(args.batches_dir)
    plan = _read_plan(batches_dir)
    prompts = [_user_text(batches_dir / batch["file"]) for batch in plan["batches"]]
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        verdicts, missing, partial = _collect_rows(args, plan, prompts, out_dir)
        n_valid, n_missing = sum(verdicts.values()), sum(missing.values())
        if n_missing == 0:
            _publish(partial)
        atomic_write_json(out_dir / MANIFEST_FILE, {
            "run_id": out_dir.name, "mode": MODE, "prompt_version": TERSE_BATCH_VERSION,
            "judge_batch_size": plan["batch_size"], "model": args.model,
            "status": "complete" if n_missing == 0 else "partial", "created_utc": created,
            "n_valid": n_valid, "n_missing": n_missing, "blinding_note": BLINDING_NOTE,
        })
    except OSError as exc:
        die(f"Cannot write the judge run in {out_dir.name}: {type(exc).__name__}", exit_code=2)
    print(f"valid={n_valid} missing={n_missing} " + " ".join(f"{k}={v}" for k, v in sorted(missing.items())))
    print("verdicts: " + " ".join(f"{k}={v}" for k, v in sorted(verdicts.items())))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Blinded third-judge kit (exploratory): render batches, collect replies.")
    sub = parser.add_subparsers(dest="command", required=True)
    rend = sub.add_parser("render", help="Write one batch file per judge call, plus batches.json")
    rend.add_argument("--input", required=True, help="Judge input JSONL (id, source_zh, reference_tr, direct_tr, "
                      "pivot_tr)")
    rend.add_argument("--round", type=int, choices=ROUNDS, default=1)
    rend.add_argument("--batch-size", type=int, default=5)
    rend.add_argument("--prompt-version", choices=(TERSE_BATCH_VERSION,), default=TERSE_BATCH_VERSION)
    rend.add_argument("--out-dir", required=True, help="New or empty directory (keep it under outputs/judgments/)")
    coll = sub.add_parser("collect", help="Parse response_NN.txt replies into a judge run directory")
    coll.add_argument("--batches-dir", required=True)
    coll.add_argument("--responses-dir", required=True)
    coll.add_argument("--out-run-dir", required=True, help="New or empty directory")
    coll.add_argument("--judge", default="claude_blind_judge")
    coll.add_argument("--model", required=True, help="Model label stored in every row and the manifest")
    args = parser.parse_args(argv)
    if args.command == "render":
        render(args)
    else:
        collect(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
