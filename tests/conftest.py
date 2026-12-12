"""Shared pytest fixtures for the human blind label tests."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from human_blind_data import ROOT, Env, make_env


@pytest.fixture
def env(tmp_path: Path) -> Env:
    return make_env(tmp_path)


@pytest.fixture
def env_same(tmp_path: Path) -> Env:
    return make_env(tmp_path, same=True)


@pytest.fixture
def cli() -> ModuleType:
    spec = importlib.util.spec_from_file_location("human_blind_cli", ROOT / "scripts/human_blind_labels.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.GIT == "git"
    return mod
