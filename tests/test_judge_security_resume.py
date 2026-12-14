"""Provenance, provider authorization, key protection, manifests, resume, council review reasons (Mohamed's PR)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from judge_stubs import RecordingJudge, load_script, make_item

from ch2tr.judging.council import (
    MockJudgeClient,
    build_council_rows,
    items_for_judge,
    live_authorization_blockers,
    run_judge_rounds,
)
from ch2tr.judging.jev import BudgetExceeded, BudgetGuard, JevJudge, jev_blockers
from ch2tr.judging.manifest import read_manifest
from ch2tr.judging.provenance import (
    RESTRICTED,
    TEAM,
    TrustedInventory,
    load_candidate_inventory,
    load_trusted_inventory,
    provider_authorization_problems,
)
from ch2tr.utils.hashing import read_jsonl, sha256_file, sha256_text, write_jsonl

ROOT = Path(__file__).resolve().parents[1]
DIAG_FILES = [ROOT / "data/diagnostics/zh_tr_diagnostics.jsonl", ROOT / "data/diagnostics/zh_tr_diagnostics_reverse.jsonl"]
SPLITS = [ROOT / "data/splits/dev_997.ids.jsonl", ROOT / "data/splits/devtest_1012.ids.jsonl"]
DIAG = read_jsonl(DIAG_FILES[0])[0]
REV = read_jsonl(DIAG_FILES[1])[0]


def _diag_item(direct: str = "Bir.", pivot: str = "Iki.") -> dict[str, str]:
    return make_item(DIAG["id"], DIAG["source_zh"], DIAG["reference_tr"], direct, pivot)


def _inv(**kw: Any) -> TrustedInventory:
    inv = load_trusted_inventory(DIAG_FILES, [p for p in SPLITS if p.is_file()])
    for k, v in kw.items():
        setattr(inv, k, v)
    return inv


# ---- provenance ----

def test_team_diagnostic_is_trusted_only_with_its_own_text() -> None:
    inv = _inv()
    assert inv.classify(_diag_item()) == TEAM
    other = read_jsonl(DIAG_FILES[0])[1]
    swapped = make_item(DIAG["id"], other["source_zh"], other["reference_tr"])  # real team text, wrong id
    assert inv.classify(swapped) == RESTRICTED
    assert inv.classify(make_item("flores_devtest_0001", DIAG["source_zh"], DIAG["reference_tr"])) == RESTRICTED


def test_flores_hash_in_any_field_makes_the_item_restricted() -> None:
    """Catches a FLORES+ sentence disguised as a candidate translation of a team diagnostic."""
    fake_flores = "Bu cümle FLORES+ yerine geçen bir test cümlesidir."
    inv = _inv(flores_hashes=frozenset({sha256_text(fake_flores)}))
    assert inv.classify(_diag_item(direct=fake_flores)) == RESTRICTED
    gemini = RecordingJudge("gemini", flores_allowed=False)
    with pytest.raises(SystemExit):
        items_for_judge(gemini, [_diag_item(direct=fake_flores)], inv)


def test_candidate_inventory_binds_candidates_to_their_item() -> None:
    inv = _inv(candidates={DIAG["id"]: {sha256_text("Bir."), sha256_text("Iki.")}})
    assert inv.classify(_diag_item()) == TEAM
    assert inv.classify(_diag_item(direct="Başka bir metin.")) == RESTRICTED


def test_reverse_inventory_uses_swapped_roles() -> None:
    inv = load_trusted_inventory(DIAG_FILES, direction="tr-zh")
    item = {"id": REV["id"], "source_tr": REV["reference_tr"], "reference_zh": REV["source_zh"],
            "direct_zh": "甲。", "pivot_zh": "乙。"}
    assert inv.classify(item, "tr-zh") == TEAM
    assert DIAG["id"] not in inv.diagnostics


def _translation_run(tmp_path: Path, **overrides: Any) -> Path:
    preds = tmp_path / "outputs/translations/sys/predictions.jsonl"
    write_jsonl(preds, [{"id": DIAG["id"], "hypothesis": "Bir."}])
    manifest = {"is_mock": False, "run_status": "completed", "input_file": "data/diagnostics/zh_tr_diagnostics.jsonl",
                "predictions_file": "outputs/translations/sys/predictions.jsonl",
                "predictions_sha256": sha256_file(preds), **overrides}
    path = tmp_path / "run-manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_candidate_manifest_must_be_a_verified_diagnostics_run(tmp_path: Path) -> None:
    assert load_candidate_inventory([_translation_run(tmp_path)], tmp_path) == {DIAG["id"]: {sha256_text("Bir.")}}
    for bad in ({"is_mock": True}, {"run_status": "failed"}, {"input_file": "data/raw/test_300.jsonl"},
                {"predictions_sha256": "0" * 64}):
        with pytest.raises(ValueError):
            load_candidate_inventory([_translation_run(tmp_path, **bad)], tmp_path)


# ---- provider authorization ----

OK = {"data_use_decision": "approved, Raouf, 2026-12-11", "access_tier": "paid"}


@pytest.mark.parametrize(
    ("cfg", "blocked"),
    [
        (OK, False),
        (OK | {"access_tier": "trial_terms_reviewed"}, False),
        (OK | {"access_tier": "free"}, True),
        (OK | {"access_tier": "unknown"}, True),
        ({"data_use_decision": "approved, Raouf, 2026-12-11"}, True),
        (OK | {"data_use_decision": "yes"}, True),  # no date: not a recorded decision
        (OK | {"data_use_decision": None}, True),
    ],
)
def test_flores_needs_dated_decision_and_non_free_tier(cfg: dict, blocked: bool) -> None:
    assert bool(provider_authorization_problems("nim_judge", cfg, sees_restricted=True)) is blocked


def test_restricted_class_needs_no_flores_authorization_and_config_cannot_unlock_it() -> None:
    assert provider_authorization_problems("gemini_judge", {"access_tier": "free"}, sees_restricted=False) == []
    gemini = RecordingJudge("gemini", flores_allowed=False)
    flores = make_item("flores_devtest_0001")
    assert items_for_judge(gemini, [flores, _diag_item()], _inv()) == [_diag_item()]


def test_claude_needs_a_recorded_access_arrangement() -> None:
    assert any("access_arrangement" in p for p in live_authorization_blockers("claude_judge", OK))
    assert live_authorization_blockers("claude_judge", OK | {"access_arrangement": "team key, Raouf, 2026-12-11"}) == []


def test_shipped_config_authorizes_only_nim_for_flores() -> None:
    yaml = pytest.importorskip("yaml")
    judges = yaml.safe_load((ROOT / "configs/judges.yaml").read_text("utf-8"))["judges"]
    assert live_authorization_blockers("nim_judge", judges["nim_judge"]) == []  # trial_terms_reviewed + dated decision
    assert live_authorization_blockers("claude_judge", judges["claude_judge"])
    assert jev_blockers(judges["jev_judge"])


def test_live_run_is_blocked_by_unapproved_v2_prompts(tmp_path: Path) -> None:
    mod = load_script("05_run_judges.py")
    assert mod.prompt_blockers({"prompt_version": "v2"}, "v2")
    assert mod.prompt_blockers({"prompt_v2_approval": "approved, Raouf, 2026-12-11"}, "v2") == []
    assert mod.prompt_blockers({}, "v1") == []


# ---- API key protection ----

class LeakyJudge(MockJudgeClient):
    def judge(self, prompt: str, round_num: int) -> str:
        raise RuntimeError(f"401 invalid key {os.environ['ANTHROPIC_API_KEY']} for prompt {prompt[:30]}")


def test_provider_error_never_prints_the_key_or_the_prompt(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-0123456789abcdef")
    with pytest.raises(SystemExit):
        run_judge_rounds([make_item("x1", "秘密源句子内容")], [LeakyJudge("leaky")], tmp_path, max_attempts=2)
    err = capsys.readouterr().err
    assert "sk-ant-test" not in err and "秘密源句子内容" not in err and "provider_error:RuntimeError" in err
    (run_dir,) = tmp_path.glob("run_*")
    manifest_text = (run_dir / "run_manifest.json").read_text("utf-8")
    assert "sk-ant-test" not in manifest_text and "秘密源句子内容" not in manifest_text


# ---- Jev ----

def test_jev_disabled_and_unbounded_spend_blocked(tmp_path: Path) -> None:
    assert jev_blockers(None) and jev_blockers({"enabled": False})
    cfg = {"enabled": True, "model": "m", "endpoint": "e", "api_key_env": "JEV_API_KEY", "authorized_by": "Raouf",
           "api_contract": {"doc_url": "u", "verified_on": "2026-12-11", "verified_by": "Raouf"},
           "max_cost_per_call_usd": 0.01, "budget_usd": 5.0}
    assert jev_blockers(cfg) == []
    assert jev_blockers(cfg | {"max_cost_per_call_usd": None})
    assert jev_blockers(cfg | {"budget_usd": 6})
    with pytest.raises(SystemExit):
        JevJudge("jev", {"enabled": False})
    assert JevJudge.flores_allowed is False and JevJudge.role == "supplementary"


def test_budget_guard_refuses_before_crossing_the_limit(tmp_path: Path) -> None:
    guard = BudgetGuard(0.05, 0.02, tmp_path / "ledger.jsonl")
    guard.reserve("a")
    guard.reserve("b")
    assert guard.remaining_calls() == 0
    with pytest.raises(BudgetExceeded):
        guard.reserve("c")
    assert guard.spent() == pytest.approx(0.04)
    with pytest.raises(ValueError):
        BudgetGuard(5.01, 0.01, tmp_path / "x.jsonl")


# ---- manifest, statelessness, resume ----

def _items(n: int) -> list[dict[str, str]]:
    return [make_item(f"synth_{i:03d}", f"测试第{i}句。", f"Ref {i}.", f"Bir {i}.", f"Iki {i}.") for i in range(n)]


def test_manifest_records_non_sensitive_run_metadata(tmp_path: Path) -> None:
    items = _items(3)
    res = run_judge_rounds(items, [MockJudgeClient("m1"), MockJudgeClient("m2")], tmp_path, prompt_version="v2",
                           run_metadata={"config_sha256": "c" * 64})
    m = read_manifest(res["run_dir"])
    for key in ("run_id", "created_utc", "finished_utc", "duration_sec", "direction", "git_commit", "protocol_version",
                "prompt_template_sha256", "items_sha256", "config_sha256", "expected_counts", "completed_counts",
                "retry_counts", "output_sha256", "judges", "mode"):
        assert key in m, key
    assert m["status"] == "complete" and m["mode"] == "mock" and m["prompt_version"] == "v2"
    assert m["completed_counts"] == {j: {"round1": 3, "round2": 3, "round3": 3} for j in ("m1", "m2")}
    assert set(m["output_sha256"]) == {f"round{r}_{j}.jsonl" for r in (1, 2, 3) for j in ("m1", "m2")} | {"council.jsonl"}
    text = json.dumps(m, ensure_ascii=False)
    assert all(it["source_zh"] not in text and it["direct_tr"] not in text for it in items)


def test_each_call_is_stateless(tmp_path: Path) -> None:
    """Catches a judge seeing its Round 1 answer (or any other reply) in a later prompt."""
    judge = RecordingJudge("rec")
    run_judge_rounds(_items(2), [judge], tmp_path, prompt_version="v2")
    assert len(judge.calls) == 6
    assert not any("SYNTHETIC mock judgment" in p or '"verdict"' in p.split("Return strict JSON")[0]
                   for _, p in judge.calls)


class StopAfter(MockJudgeClient):
    """Raises on every call after `budget` successful ones (a provider outage)."""

    def __init__(self, name: str, budget: int) -> None:
        super().__init__(name)
        self.budget, self.calls = budget, 0

    def judge(self, prompt: str, round_num: int) -> str:
        self.calls += 1
        if self.calls > self.budget:
            raise ConnectionError("down")
        return super().judge(prompt, round_num)


def test_resume_finishes_an_interrupted_run_without_rejudging(tmp_path: Path) -> None:
    items = _items(4)
    with pytest.raises(SystemExit):
        run_judge_rounds(items, [StopAfter("m1", 6)], tmp_path, max_attempts=1)
    (run_dir,) = tmp_path.glob("run_*")
    m = read_manifest(run_dir)
    assert m["status"] == "incomplete" and m["failure"]["code"] == "provider_error:ConnectionError"
    resumed = StopAfter("m1", 10**6)
    res = run_judge_rounds(items, [resumed], tmp_path, max_attempts=1, resume_dir=run_dir)
    assert resumed.calls == 12 - 6  # only the items not yet checkpointed
    fresh = run_judge_rounds(items, [MockJudgeClient("m1")], tmp_path / "fresh")
    for rnd in (1, 2, 3):
        got = [(r["id"], r["verdict_system"]) for r in read_jsonl(Path(res["run_dir"]) / f"round{rnd}_m1.jsonl")]
        want = [(r["id"], r["verdict_system"]) for r in read_jsonl(Path(fresh["run_dir"]) / f"round{rnd}_m1.jsonl")]
        assert got == want
    assert read_manifest(run_dir)["status"] == "complete"


def test_resume_refuses_changed_input_or_prompts(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    items = _items(3)
    with pytest.raises(SystemExit):
        run_judge_rounds(items, [StopAfter("m1", 2)], tmp_path, max_attempts=1)
    (run_dir,) = tmp_path.glob("run_*")
    for kwargs in ({"items": items[:2]}, {"prompt_version": "v2"}, {"judges": [MockJudgeClient("other")]}):
        args = {"items": items, "judges": [MockJudgeClient("m1")], "prompt_version": "v1"} | kwargs
        with pytest.raises(SystemExit):
            run_judge_rounds(args["items"], args["judges"], tmp_path, max_attempts=1,
                             prompt_version=args["prompt_version"], resume_dir=run_dir)
        assert "Resume refused" in capsys.readouterr().err


def test_resume_refuses_a_complete_run(tmp_path: Path) -> None:
    res = run_judge_rounds(_items(1), [MockJudgeClient("m1")], tmp_path)
    with pytest.raises(SystemExit):
        run_judge_rounds(_items(1), [MockJudgeClient("m1")], tmp_path, resume_dir=res["run_dir"])


# ---- council review reasons ----

def _council(votes: dict[int, dict[str, str]], conflicts: dict[str, bool] | None = None,
             panel: list[str] | None = None) -> dict[str, Any]:
    by_round = {rnd: {j: [{"id": "x", "verdict_system": v,
                           **({"source_ref_conflict": (conflicts or {}).get(j, False)} if rnd == 3 else {})}]
                      for j, v in vs.items()} for rnd, vs in votes.items()}
    return build_council_rows([make_item("x")], by_round, expected_panels=None if panel is None else {"x": panel})[0]


D2, P2 = {"n": "DIRECT", "c": "DIRECT"}, {"n": "PIVOT", "c": "PIVOT"}


@pytest.mark.parametrize(
    ("votes", "conflicts", "reasons", "needs"),
    [
        ({1: D2, 2: D2, 3: D2}, None, [], False),
        ({1: D2, 2: P2, 3: {"n": "REVIEW", "c": "REVIEW"}}, None, ["round3_review_votes", "direct_pivot_reversal"], True),
        ({1: D2, 2: {"n": "TIE", "c": "TIE"}, 3: D2}, None,
         ["tie_preference_disagreement", "reference_aware_disagrees"], True),
        ({1: D2, 2: {"n": "DIRECT", "c": "PIVOT"}, 3: D2}, None,
         ["round2_split", "position_flip_to_review", "reference_aware_disagrees"], True),
        ({1: {"n": "REVIEW", "c": "REVIEW"}, 2: {"n": "REVIEW", "c": "REVIEW"}, 3: D2}, None,
         ["round1_review_votes", "round2_review_votes", "reference_aware_disagrees"], True),
        ({1: D2, 2: D2, 3: P2}, None, ["reference_aware_disagrees"], True),
        ({1: D2, 2: D2, 3: D2}, {"n": True}, ["source_ref_conflict"], True),
    ],
    ids=["agree", "reversal", "tie-vs-pref", "split", "review-votes", "r3-change", "conflict"],
)
def test_review_reasons(votes: dict, conflicts: dict | None, reasons: list[str], needs: bool) -> None:
    row = _council(votes, conflicts)
    assert row["review_reasons"] == reasons and row["needs_human_review"] is needs


def test_reference_aware_decision_never_overwrites_the_reference_free_one() -> None:
    row = _council({1: D2, 2: D2, 3: P2})
    assert row["final"] == "DIRECT" and row["r3_council"] == "PIVOT" and row["r3_preference_change"] is True


def test_judge_level_position_inconsistency_is_recorded() -> None:
    row = _council({1: {"n": "DIRECT", "c": "DIRECT", "g": "PIVOT"}, 2: {"n": "DIRECT", "c": "DIRECT", "g": "DIRECT"},
                    3: D2 | {"g": "DIRECT"}})
    assert row["position_inconsistent_judges"] == ["g"] and row["final"] == "DIRECT"


def test_missing_vote_is_a_technical_error_not_review(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        _council({1: {"n": "DIRECT"}, 2: D2, 3: D2}, panel=["n", "c"])
    assert "expected" in capsys.readouterr().err


def test_duplicate_judgment_is_refused() -> None:
    by_round = {1: {"n": [{"id": "x", "verdict_system": "DIRECT"}, {"id": "x", "verdict_system": "PIVOT"}]}}
    with pytest.raises(SystemExit):
        build_council_rows([make_item("x")], by_round)


# ---- 06 refuses what it must ----

def _run06(run_dir: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(ROOT / "scripts/06_compute_kappa.py"), "--judgments-dir", str(run_dir),
                           "--human-labels", str(run_dir / "none.jsonl"), "--no-figures", *extra],
                          capture_output=True, text=True, check=False)


def test_06_refuses_tampered_outputs_and_mock_publication(tmp_path: Path) -> None:
    res = run_judge_rounds(_items(4), [MockJudgeClient("m1"), MockJudgeClient("m2")], tmp_path)
    run_dir = Path(res["run_dir"])
    target = ROOT / "results/kappa_report.json"
    before = target.read_bytes() if target.exists() else None  # the published live report, if committed
    published = _run06(run_dir, "--output", str(target))
    assert published.returncode == 2 and "Mock" in published.stderr
    assert (target.read_bytes() if target.exists() else None) == before
    ok = _run06(run_dir)
    assert ok.returncode == 0, ok.stderr
    assert "MOCK" in ok.stdout
    report = json.loads((run_dir / "kappa_report.MOCK.json").read_text("utf-8"))
    assert report["synthetic"] is True and report["mode"] == "mock"
    with (run_dir / "round1_m1.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"id": "synth_000", "verdict": "A"}) + "\n")
    tampered = _run06(run_dir)
    assert tampered.returncode == 2 and "changed after the run" in tampered.stderr


def test_06_refuses_an_incomplete_manifest(tmp_path: Path) -> None:
    res = run_judge_rounds(_items(2), [MockJudgeClient("m1")], tmp_path)
    run_dir = Path(res["run_dir"])
    manifest = json.loads((run_dir / "run_manifest.json").read_text("utf-8"))
    (run_dir / "run_manifest.json").write_text(json.dumps(manifest | {"status": "in_progress"}), encoding="utf-8")
    proc = _run06(run_dir)
    assert proc.returncode == 2 and "not 'complete'" in proc.stderr


def test_06_checks_expected_ids(tmp_path: Path) -> None:
    res = run_judge_rounds(_items(2), [MockJudgeClient("m1")], tmp_path)
    ids = tmp_path / "ids.jsonl"
    write_jsonl(ids, [{"id": "synth_000"}, {"id": "synth_001"}, {"id": "synth_002"}])
    proc = _run06(Path(res["run_dir"]), "--expected-ids", str(ids))
    assert proc.returncode == 2 and "synth_002" in proc.stderr


@pytest.mark.parametrize(("n", "blocked"), [(49, True), (50, False), (100, False), (101, True)])
def test_full_live_run_needs_between_50_and_100_locked_labels(tmp_path: Path, n: int, blocked: bool) -> None:
    """Team rule (PR #6 MIN_HUMAN_LABELS, TEAM_TASKS): >= 50 locked labels, at most the 100 planned slots. A run that
    passes this gate stops at the next gate (no keys in this sandbox), so no judge is ever called here."""
    labels, lock = tmp_path / "labels.jsonl", tmp_path / "labels.sha256"
    write_jsonl(labels, [{"id": f"flores_devtest_{i:04d}", "annotator": "SYNTHETIC", "scope": "hop2_en_to_tr_and_"
                          "monolingual_tr", "verdict_system": "TIE", "notes": ""} for i in range(n)])
    lock.write_text(sha256_file(labels) + "\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/05_run_judges.py"), "--config",
                           str(ROOT / "configs/judges.yaml"), "--input", str(tmp_path / "absent.jsonl"),
                           "--output-dir", str(tmp_path / "out"), "--human-labels", str(labels),
                           "--human-labels-lock", str(lock)], cwd=tmp_path, env=env,
                          capture_output=True, text=True, check=False)
    assert proc.returncode == 2
    assert ("Full judge run blocked" in proc.stderr) is blocked, proc.stderr
    assert not (tmp_path / "out").exists()


def test_jev_key_name_matches_typesafe_client_and_is_redacted() -> None:
    """The Jev judge key is TypeSafe AI's TYPESAFE_API_KEY: config names it and log redaction covers it."""
    import yaml

    from ch2tr.judging.parsing import SECRET_ENV_VARS

    cfg = yaml.safe_load((Path(__file__).resolve().parents[1] / "configs" / "judges.yaml").read_text(encoding="utf-8"))
    assert cfg["judges"]["jev_judge"]["api_key_env"] == "TYPESAFE_API_KEY"
    assert "TYPESAFE_API_KEY" in SECRET_ENV_VARS
