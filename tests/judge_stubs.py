"""Shared stand-ins for the judge tests: a recording mock judge, an item builder, the council row keys."""

from __future__ import annotations

import importlib.util
import re
import types
from pathlib import Path
from typing import Any

from ch2tr.judging.council import MockJudgeClient

COUNCIL_KEYS = {
    "id", "stratum", "judges", "r1_votes", "r2_votes", "r3_votes",
    "r1_council", "r2_council", "r3_council", "final", "source_ref_conflict_any",
    # added by Mohamed's judge-engineering PR: explicit escalation reasons, reference-aware change, direction
    "direction", "r3_preference_change", "position_inconsistent_judges", "needs_human_review", "review_reasons",
}  # fmt: skip


class RecordingJudge(MockJudgeClient):
    """Mock judge that remembers every call: `calls` as (round, prompt), `prompts` as the prompts alone."""

    def __init__(self, name: str = "rec", flores_allowed: bool = True) -> None:
        super().__init__(name, flores_allowed=flores_allowed)
        self.calls: list[tuple[int, str]] = []
        self.prompts: list[str] = []

    def judge(self, prompt: str, round_num: int) -> str:
        self.calls.append((round_num, prompt))
        self.prompts.append(prompt)
        return super().judge(prompt, round_num)


def make_item(item_id: str, source: str = "测试句子。", reference: str = "Ref.",
              direct: str = "Bir.", pivot: str = "Iki.") -> dict[str, Any]:
    return {"id": item_id, "source_zh": source, "reference_tr": reference, "direct_tr": direct, "pivot_tr": pivot}


def load_script(filename: str) -> types.ModuleType:
    """Import `scripts/<filename>` as a module without running its `__main__` block."""
    path = Path(__file__).resolve().parents[1] / "scripts" / filename
    name = "script_" + re.sub(r"\W", "_", path.stem)
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
