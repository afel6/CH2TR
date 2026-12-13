"""Environment inspection: Python version, CUDA/GPU, package versions, gated HF access."""

from __future__ import annotations

import importlib.metadata
import os
import platform
import sys
from pathlib import Path
from typing import Any

TRACKED_PACKAGES = [
    "transformers",
    "datasets",
    "huggingface-hub",
    "sacrebleu",
    "unbabel-comet",
    "scipy",
    "scikit-learn",
    "statsmodels",
    "nltk",
    "openai",
    "anthropic",
    "google-genai",
    "opustools",
    "sentencepiece",
    "matplotlib",
    "pandas",
    "PyYAML",
    "pytest",
    "torch",
]


# Gated repos the pipeline needs; access requires accepted terms + a logged-in token on the owner's own
# Hugging Face account. The data owner logs in, not Raouf, and never through an automated tool (BLOCKED.md items 4a, 4b).
GATED_REPOS = (("openlanguagedata/flores_plus", "dataset"), ("Unbabel/wmt22-cometkiwi-da", "model"))
GATED_REPO_OWNERS = {
    "openlanguagedata/flores_plus": "Almutesim (Sam-Ali23, Data)",
    "Unbabel/wmt22-cometkiwi-da": "Abdullah (abdu3061, Metrics)",
}


def gated_login_note(repo_id: str) -> str:
    return f"{GATED_REPO_OWNERS[repo_id]} accepts the terms and runs 'hf auth login' on their own account; not Raouf, never an automated tool"


def gated_access_status(api: Any = None) -> dict[str, str]:
    """auth_check each gated repo. (dataset_info succeeds unauthenticated on gated repos, so it proves nothing.)"""
    if api is None:
        from huggingface_hub import HfApi  # type: ignore

        api = HfApi()
    status: dict[str, str] = {}
    for repo_id, repo_type in GATED_REPOS:
        try:
            api.auth_check(repo_id, repo_type=repo_type)
            status[repo_id] = "accessible"
        except Exception as exc:  # GatedRepoError, RepositoryNotFoundError, network errors
            status[repo_id] = f"blocked: {type(exc).__name__} ({gated_login_note(repo_id)}; see BLOCKED.md)"
    return status


def load_env_file(path: str | Path = ".env") -> int:
    """Copy KEY=VALUE lines from a local .env into os.environ (existing vars win). Never logs values."""
    p = Path(path)
    if not p.is_file():
        return 0
    loaded = 0
    for line in p.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().removeprefix("export ").partition("=")
        key, value = key.strip(), value.strip().strip("'\"")
        if not sep or not key or key.startswith("#") or not value or key in os.environ:
            continue
        os.environ[key] = value
        loaded += 1
    return loaded


def cuda_device_problem(torch: Any) -> str | None:
    """Why `--device cuda` cannot run here, or None: no usable CUDA, or no kernels for this GPU's arch."""
    if not torch.cuda.is_available():
        return (
            f"--device cuda requested but torch.cuda.is_available() is False (torch {torch.__version__}); "
            "install requirements/gpu.txt on the GPU machine"
        )
    major, minor = torch.cuda.get_device_capability(0)
    archs = torch.cuda.get_arch_list()
    if not any(_arch_runs_on(a, major, minor) for a in archs):
        return f"torch {torch.__version__} has no kernels for {torch.cuda.get_device_name(0)} (sm_{major}{minor}); built for {archs}"
    return None


def _arch_runs_on(arch: str, major: int, minor: int) -> bool:
    """CUDA binary compatibility: sm_XY cubins run on X.z for z >= Y (same major); compute_XY PTX JITs on any GPU >= X.Y."""
    kind, _, digits = arch.partition("_")
    if not digits.isdigit() or len(digits) < 2:
        return False  # e.g. sm_90a: arch-specific, runs only on that exact GPU; not worth special-casing
    a_major, a_minor = int(digits[:-1]), int(digits[-1])
    if kind == "sm":
        return a_major == major and a_minor <= minor
    return kind == "compute" and (a_major, a_minor) <= (major, minor)


def check_environment(check_gated_hf: bool = False, require_cuda: bool = False) -> dict[str, Any]:
    """Inspect Python, GPU/CUDA, installed package versions, and optional gated HF access."""
    packages: dict[str, str] = {}
    for pkg in TRACKED_PACKAGES:
        try:
            packages[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            packages[pkg] = "NOT_INSTALLED"

    gpu_info: dict[str, Any] = {"cuda_available": False, "device_count": 0, "device_name": None}
    try:
        import torch  # type: ignore

        cuda_ok = bool(torch.cuda.is_available())
        gpu_info["cuda_available"] = cuda_ok
        if cuda_ok:
            gpu_info["device_count"] = int(torch.cuda.device_count())
            gpu_info["device_name"] = str(torch.cuda.get_device_name(0))
            major, minor = torch.cuda.get_device_capability(0)
            gpu_info["device_arch"] = f"sm_{major}{minor}"
            gpu_info["arch_list"] = list(torch.cuda.get_arch_list())
        if require_cuda:
            gpu_info["cuda_problem"] = cuda_device_problem(torch)
    except ImportError:
        gpu_info["note"] = "torch not installed (CPU / lean dev environment)"
        if require_cuda:
            gpu_info["cuda_problem"] = "--device cuda requested but torch is not installed; install requirements/gpu.txt"

    token_present = bool(
        os.environ.get("HF_TOKEN")
        or os.environ.get("HUGGING_FACE_HUB_TOKEN")
        or (Path.home() / ".cache" / "huggingface" / "token").exists()
    )
    hf_status: dict[str, Any] = {"token_present": token_present, "gated_check": "skipped"}
    if check_gated_hf:
        try:
            hf_status["gated_check"] = gated_access_status()
        except ImportError:
            hf_status["gated_check"] = "huggingface_hub not installed"

    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    py_pinned_ok = (3, 11) <= sys.version_info[:2] < (3, 13)
    try:
        plat = platform.platform()
    except (OSError, KeyError):
        # CPython 3.12 on Windows can raise OSError/KeyError if WMI times out inside platform.platform().
        plat = sys.platform

    return {
        "python_version": py_ver,
        "python_pinned_ok": py_pinned_ok,
        "platform": plat,
        "gpu": gpu_info,
        "huggingface": hf_status,
        "packages": packages,
    }
