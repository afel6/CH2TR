"""Offline tests for environment checks (fake Hub API; no network, no tokens)."""

from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from ch2tr.utils.env import GATED_REPOS, check_environment, cuda_device_problem, gated_access_status, load_env_file

ROOT = Path(__file__).resolve().parent.parent


class _FakeCuda:
    def __init__(self, available: bool, capability: tuple[int, int] = (12, 0), archs: tuple[str, ...] = ("sm_120",)) -> None:
        self.available, self.capability, self.archs = available, capability, archs

    def is_available(self) -> bool:
        return self.available

    def device_count(self) -> int:
        return int(self.available)

    def get_device_name(self, index: int = 0) -> str:
        return "Fake RTX"

    def get_device_capability(self, index: int = 0) -> tuple[int, int]:
        return self.capability

    def get_arch_list(self) -> list[str]:
        return list(self.archs)


def _fake_torch(**kw: object) -> SimpleNamespace:
    return SimpleNamespace(__version__="0.0+fake", cuda=_FakeCuda(**kw))  # type: ignore[arg-type]


def test_cuda_device_problem_cases() -> None:
    assert "is_available() is False" in (cuda_device_problem(_fake_torch(available=False)) or "")
    missing = cuda_device_problem(_fake_torch(available=True, capability=(12, 0), archs=("sm_75", "sm_86")))
    assert missing is not None and "sm_120" in missing
    assert cuda_device_problem(_fake_torch(available=True)) is None
    assert cuda_device_problem(_fake_torch(available=True, capability=(7, 5), archs=("sm_75",))) is None  # T4


@pytest.mark.parametrize(
    ("capability", "archs", "runs"),
    [
        ((8, 9), ("sm_80", "sm_86", "sm_90"), True),  # L4 / RTX 40: sm_86 cubins run on 8.9 (same major, lower minor)
        ((7, 5), ("sm_80", "sm_86"), False),  # cubins never run on an older GPU
        ((12, 0), ("sm_90", "sm_100"), False),  # nor across a major version
        ((12, 0), ("sm_90", "compute_90"), True),  # PTX JIT-compiles for any newer GPU
        ((8, 0), ("compute_86",), False),  # but not for an older one
    ],
)
def test_cuda_arch_follows_binary_compatibility(capability: tuple[int, int], archs: tuple[str, ...], runs: bool) -> None:
    problem = cuda_device_problem(_fake_torch(available=True, capability=capability, archs=archs))
    assert (problem is None) is runs


def test_env_file_accepts_export_lines(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("CH2TR_TEST_EXPORTED", raising=False)
    env = tmp_path / "local.env"
    env.write_text("export CH2TR_TEST_EXPORTED=abc\n", encoding="utf-8")
    assert load_env_file(env) == 1
    assert os.environ["CH2TR_TEST_EXPORTED"] == "abc"
    monkeypatch.delenv("CH2TR_TEST_EXPORTED")


def test_resolve_device_dies_when_cuda_requested_but_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    from ch2tr.translation.nllb import _resolve_device

    monkeypatch.setitem(sys.modules, "torch", _fake_torch(available=False))
    with pytest.raises(SystemExit):
        _resolve_device("cuda")
    assert _resolve_device("cpu") == "cpu"
    assert _resolve_device(None) == "cpu"


def test_check_env_device_cuda_fails_loudly(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setitem(sys.modules, "torch", _fake_torch(available=False))
    assert check_environment(require_cuda=True)["gpu"]["cuda_problem"]
    assert "cuda_problem" not in check_environment()["gpu"]
    monkeypatch.setattr(sys, "argv", ["check_env.py", "--device", "cuda"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(ROOT / "scripts/check_env.py"), run_name="__main__")
    assert exc.value.code != 0
    assert "is_available() is False" in capsys.readouterr().err


class _FakeApi:
    def __init__(self, denied: set[str]) -> None:
        self.denied = denied
        self.calls: list[tuple[str, str | None]] = []

    def auth_check(self, repo_id: str, repo_type: str | None = None) -> None:
        self.calls.append((repo_id, repo_type))
        if repo_id in self.denied:
            raise PermissionError("terms not accepted")


def test_gated_access_checks_flores_and_cometkiwi_with_auth_check() -> None:
    api = _FakeApi(denied={"Unbabel/wmt22-cometkiwi-da"})
    status = gated_access_status(api)
    assert api.calls == list(GATED_REPOS)
    assert status["openlanguagedata/flores_plus"] == "accessible"
    assert status["Unbabel/wmt22-cometkiwi-da"].startswith("blocked")
    assert ("openlanguagedata/flores_plus", "dataset") in GATED_REPOS


def test_gated_message_names_the_data_owner_never_raouf() -> None:
    status = gated_access_status(_FakeApi(denied={repo for repo, _ in GATED_REPOS}))
    assert "Almutesim" in status["openlanguagedata/flores_plus"]
    assert "Abdullah" in status["Unbabel/wmt22-cometkiwi-da"]
    assert all("own account; not Raouf, never an automated tool" in s for s in status.values())
