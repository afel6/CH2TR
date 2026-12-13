"""Optional Jev (TypeSafe AI) judge: disabled by default, isolated from the council, hard-capped spend.

Status (2026-12-10): BLOCKED. No official Jev API documentation or access has reached the repo, so this module
contains no endpoint, SDK call or model name; inventing one is not allowed (docs/open-items.md item 12). What is here is the
scaffolding that must hold once Raouf supplies the documented contract:

  * `jev_blockers(cfg)` refuses construction unless the config says enabled, records a verified API contract (doc
    URL, date, who verified), a model id, an upper-bound cost per call, a budget no larger than the $5 credit, and
    Raouf's authorization;
  * `BudgetGuard` keeps a local, gitignored spend ledger and refuses any call whose worst-case cost would cross the
    budget; spend that cannot be bounded means no call;
  * the class constant `flores_allowed = False` routes it team diagnostics only, the same as Gemini, until a dated
    FLORES+ data-use decision exists for Jev (and that change is a code review, not a config switch);
  * `role = "supplementary"`: its votes never enter the council, Fleiss' kappa or the headline (kappa.py).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from ch2tr.utils.logging import die

JEV_CREDIT_LIMIT_USD = 5.0
JEV_LEDGER_DEFAULT = "outputs/judgments/jev_spend_ledger.jsonl"  # gitignored (outputs/judgments/)
REQUIRED_CONTRACT_KEYS = ("doc_url", "verified_on", "verified_by")


def jev_blockers(cfg: dict[str, Any] | None) -> list[str]:
    """Every reason the Jev judge must not be built. Empty list only when all human decisions are recorded."""
    if not cfg or cfg.get("enabled") is not True:
        return ["jev_judge: disabled (enabled: false); optional bonus judge, docs/open-items.md item 12"]
    problems = []
    contract = cfg.get("api_contract") or {}
    missing = [k for k in REQUIRED_CONTRACT_KEYS if not str(contract.get(k) or "").strip()]
    if missing:
        problems.append(f"jev_judge: api_contract needs {missing} from the official Jev documentation")
    for key in ("model", "endpoint", "api_key_env", "authorized_by"):
        if not str(cfg.get(key) or "").strip():
            problems.append(f"jev_judge: '{key}' not recorded")
    cost = cfg.get("max_cost_per_call_usd")
    if not isinstance(cost, (int, float)) or isinstance(cost, bool) or cost <= 0:
        problems.append("jev_judge: max_cost_per_call_usd must be a positive upper bound (unbounded spend = no call)")
    budget = cfg.get("budget_usd")
    if not isinstance(budget, (int, float)) or isinstance(budget, bool) or not 0 < budget <= JEV_CREDIT_LIMIT_USD:
        problems.append(f"jev_judge: budget_usd must be > 0 and <= {JEV_CREDIT_LIMIT_USD} (the Jev credit)")
    return problems


class BudgetExceeded(RuntimeError):
    """A call would cross the recorded budget; raised before the call is made."""


class BudgetGuard:
    """Worst-case spend ledger: every call reserves `max_cost_per_call_usd` before it is sent."""

    def __init__(self, budget_usd: float, max_cost_per_call_usd: float, ledger_path: str | Path) -> None:
        if not 0 < budget_usd <= JEV_CREDIT_LIMIT_USD:
            raise ValueError(f"budget must be in (0, {JEV_CREDIT_LIMIT_USD}]")
        if max_cost_per_call_usd <= 0:
            raise ValueError("max_cost_per_call_usd must be positive")
        self.budget = float(budget_usd)
        self.per_call = float(max_cost_per_call_usd)
        self.ledger = Path(ledger_path)

    def spent(self) -> float:
        if not self.ledger.is_file():
            return 0.0
        return sum(float(json.loads(ln)["reserved_usd"]) for ln in self.ledger.read_text("utf-8").splitlines() if ln.strip())

    def remaining_calls(self) -> int:
        return max(0, int((self.budget - self.spent()) // self.per_call + 1e-9))

    def reserve(self, note: str) -> None:
        """Record the worst-case cost of one call, or raise BudgetExceeded without recording anything."""
        if self.spent() + self.per_call > self.budget + 1e-9:
            raise BudgetExceeded(f"Jev budget ${self.budget:.2f} would be exceeded; no call made")
        self.ledger.parent.mkdir(parents=True, exist_ok=True)
        with self.ledger.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"reserved_usd": self.per_call, "note": note[:40]}) + "\n")
            f.flush()
            os.fsync(f.fileno())


class JevJudge:
    """Placeholder adapter. Construction succeeds only when jev_blockers(cfg) is empty; judge() then still refuses
    until the documented request is implemented and reviewed (no endpoint is guessed here)."""

    flores_allowed = False
    provider = "jev_typesafe_ai"
    role = "supplementary"

    def __init__(self, name: str, cfg: dict[str, Any]) -> None:
        problems = jev_blockers(cfg)
        if problems:
            die("Jev judge blocked: " + "; ".join(problems), exit_code=2)
        self.name = name
        self.model = str(cfg["model"])
        self.settings = {"budget_usd": cfg["budget_usd"], "max_cost_per_call_usd": cfg["max_cost_per_call_usd"]}
        self.guard = BudgetGuard(cfg["budget_usd"], cfg["max_cost_per_call_usd"], cfg.get("ledger", JEV_LEDGER_DEFAULT))
        if not os.environ.get(str(cfg["api_key_env"])):
            die(f"Missing environment variable '{cfg['api_key_env']}' for judge '{name}'.", exit_code=2)

    def judge(self, prompt: str, round_num: int) -> str:
        raise NotImplementedError(
            "Jev request not implemented: add it from the official API contract recorded in configs/judges.yaml, "
            "call self.guard.reserve() before every request, and get the change reviewed"
        )
