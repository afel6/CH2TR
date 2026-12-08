"""Raouf, 2026-12-08: no billed Gemini; FLORES+ text never goes to Gemini on any tier (team diagnostics only)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from ch2tr.judging.council import (
    GEMINI_ITEMS,
    LiveGeminiJudge,
    MockJudgeClient,
    aggregate_council_round,
    live_judge_blockers,
    run_judge_rounds,
)

ROOT = Path(__file__).resolve().parents[1]
DIAG_FILES = ("data/diagnostics/zh_tr_diagnostics.jsonl", "data/diagnostics/zh_tr_diagnostics_reverse.jsonl")
TEAM = [json.loads(ln) for f in DIAG_FILES for ln in (ROOT / f).read_text(encoding="utf-8").splitlines() if ln.strip()]
TEAM_ITEMS = {(d["source_zh"], d["reference_tr"]) for d in TEAM}
FLORES_SRC = "这是一句代替弗洛雷斯的测试句子。"  # stands in for a FLORES+ source; not in the team diagnostics


class RecordingJudge(MockJudgeClient):
    def __init__(self, name: str, flores_allowed: bool) -> None:
        super().__init__(name, flores_allowed=flores_allowed)
        self.prompts: list[str] = []

    def judge(self, prompt: str, round_num: int) -> str:
        self.prompts.append(prompt)
        return super().judge(prompt, round_num)


class BareJudge:
    """A client that never declares flores_allowed: must be treated like Gemini (fail closed)."""

    def __init__(self) -> None:
        self.name = "bare"
        self.prompts: list[str] = []

    def judge(self, prompt: str, round_num: int) -> str:
        self.prompts.append(prompt)
        return MockJudgeClient().judge(prompt, round_num)


def _item(item_id: str, source: str, reference: str = "Ref.") -> dict[str, str]:
    return {"id": item_id, "source_zh": source, "reference_tr": reference, "direct_tr": "Bir.", "pivot_tr": "Iki."}


def _team_item(rec: dict[str, str]) -> dict[str, str]:
    return _item(rec["id"], rec["source_zh"], rec["reference_tr"])


MIXED = [_item("flores_devtest_0001", FLORES_SRC), _item("flores_devtest_0002", FLORES_SRC + "二"),
         _team_item(TEAM[0]), _team_item(TEAM[1])]


def test_gemini_judge_class_never_takes_flores() -> None:
    assert LiveGeminiJudge.flores_allowed is False


def test_restricted_judge_sees_team_diagnostics_only(tmp_path: Path) -> None:
    gemini, claude = RecordingJudge("gemini", flores_allowed=False), RecordingJudge("claude", flores_allowed=True)
    res = run_judge_rounds(MIXED, [gemini, claude], tmp_path, team_items=TEAM_ITEMS)
    assert len(gemini.prompts) == 2 * 3 and len(claude.prompts) == 4 * 3
    assert not any(FLORES_SRC in p for p in gemini.prompts)
    assert any(FLORES_SRC in p for p in claude.prompts)
    assert res["withheld_items"] == {"gemini": 2}
    ids = {json.loads(ln)["id"] for f in Path(res["run_dir"]).glob("round*_gemini.jsonl") for ln in f.read_text("utf-8").splitlines()}
    assert ids == {TEAM[0]["id"], TEAM[1]["id"]}


def test_judge_without_the_flag_fails_closed(tmp_path: Path) -> None:
    bare = BareJudge()
    run_judge_rounds(MIXED, [bare], tmp_path, team_items=TEAM_ITEMS)
    assert len(bare.prompts) == 2 * 3 and not any(FLORES_SRC in p for p in bare.prompts)


@pytest.mark.parametrize(
    "item",
    [_item("diag_99", FLORES_SRC), _item(TEAM[0]["id"], TEAM[0]["source_zh"], "Bir FLORES+ referansı.")],
    ids=["foreign-source", "foreign-reference"],
)
def test_diagnostic_id_with_foreign_text_is_refused(tmp_path: Path, item: dict[str, str]) -> None:
    gemini = RecordingJudge("gemini", flores_allowed=False)
    with pytest.raises(SystemExit):
        run_judge_rounds([item], [gemini], tmp_path, team_items=TEAM_ITEMS)
    assert gemini.prompts == []


def test_two_judge_split_goes_to_review() -> None:
    assert aggregate_council_round(["DIRECT", "PIVOT"]) == "REVIEW"
    assert aggregate_council_round(["PIVOT", "PIVOT"]) == "PIVOT"
    assert aggregate_council_round(["DIRECT"]) == "DIRECT"  # 1-judge dry run


def test_config_keeps_gemini_on_team_diagnostics() -> None:
    yaml = pytest.importorskip("yaml")
    cfg = yaml.safe_load((ROOT / "configs/judges.yaml").read_text(encoding="utf-8"))["judges"]["gemini_judge"]
    assert cfg["items"] == GEMINI_ITEMS
    assert live_judge_blockers("gemini_judge", cfg) == []


def _rows(ids: list[str], verdict: str) -> list[dict[str, str]]:
    return [{"id": i, "verdict_system": verdict} for i in ids]


def test_kappa_leaves_gemini_out_of_the_flores_stratum() -> None:
    pytest.importorskip("sklearn")
    pytest.importorskip("statsmodels")
    from ch2tr.judging.kappa import compute_kappa_report

    flores, diag = ["flores_devtest_0001", "flores_devtest_0002"], [TEAM[0]["id"], TEAM[1]["id"]]
    r1 = {"claude": _rows(flores + diag, "DIRECT"), "nim": _rows(flores + diag, "PIVOT"), "gemini": _rows(diag, "DIRECT")}
    report = compute_kappa_report(r1, r1)
    assert set(report["per_judge_swap"]) == {"claude", "nim"}
    assert report["council_final_distribution"] == {"REVIEW": 2}  # 1-1 split on the 2-judge panel
    assert set(report["diagnostics_stratum"]["per_judge_swap"]) == {"claude", "gemini", "nim"}


def test_kappa_refuses_judges_with_different_items() -> None:
    pytest.importorskip("sklearn")
    pytest.importorskip("statsmodels")
    from ch2tr.judging.kappa import compute_kappa_report

    r1 = {"claude": _rows(["flores_devtest_0001", "flores_devtest_0002"], "DIRECT"),
          "nim": _rows(["flores_devtest_0001", "flores_devtest_0003"], "DIRECT")}
    with pytest.raises(SystemExit):
        compute_kappa_report(r1, r1)


CJK_RUN = re.compile(r"[　-〿一-鿿！-？]{6,}")
DOC_ROOTS = ("README.md", "SUBMISSION.md", "presentation", "docs", "analysis", "configs", "evals", "experiments", "data/README.md")


def test_doc_examples_come_from_team_diagnostics() -> None:
    """README, slides and docs quote Chinese sentences only from the team's own diagnostics, never FLORES+."""
    sources = {s for s, _ in TEAM_ITEMS}
    files = [p for r in map(ROOT.joinpath, DOC_ROOTS) for p in ([r] if r.is_file() else r.rglob("*"))
             if p.is_file() and p.suffix in {".md", ".yaml", ".json", ".csv"}]
    foreign = [(p.relative_to(ROOT).as_posix(), run) for p in files for run in CJK_RUN.findall(p.read_text("utf-8"))
               if not any(run in s for s in sources)]
    assert foreign == []
