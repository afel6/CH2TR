"""Offline unit tests for standalone scripts/verify_submission.py."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_verify_submission_passes_on_repo() -> None:
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/verify_submission.py")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr} stdout={proc.stdout}"
    assert "CH2TR verify_submission OK" in proc.stdout


def test_verify_submission_fails_loudly_on_bad_repo(tmp_path: Path) -> None:
    bad_script = tmp_path / "scripts" / "verify_submission.py"
    bad_script.parent.mkdir(parents=True)
    bad_script.write_text((ROOT / "scripts/verify_submission.py").read_text(encoding="utf-8"), encoding="utf-8")

    proc = subprocess.run(
        [sys.executable, str(bad_script)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2
    assert "VERIFY FAILED:" in proc.stderr
    assert "Traceback" not in proc.stderr


def test_check_env_runs_cleanly_on_cpu() -> None:
    import json

    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_env.py")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr}"
    payload = json.loads(proc.stdout)
    assert "python_version" in payload
    assert "gpu" in payload
    assert "packages" in payload
