"""Dataset provenance and provider authorization for the judge council (fail closed).

Two questions decide whether a judge may see an item:

1. What is the item? `TrustedInventory.classify` returns `team_diagnostics` only when the id is in the committed
   team diagnostics, the item's source and reference equal that id's committed text exactly, no text hashes to a
   FLORES+ split record (`data/splits/*.ids.jsonl`), and, when a candidate inventory is loaded, both candidate
   translations are hypotheses the translation runs produced for that id. Everything else is `restricted`.
2. Who is the judge? A client may see restricted items only when its class says so (`flores_allowed is True`; the
   Gemini and Jev classes say False as a constant) AND the live config records a dated FLORES+ data-use decision
   AND an access tier that is not free or unknown (`provider_authorization_problems`). A config switch alone never
   unlocks restricted data.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping

from ch2tr.utils.hashing import read_jsonl, sha256_file, sha256_text

TEAM = "team_diagnostics"
RESTRICTED = "restricted"

# direction -> (paired-input field names) and the diagnostics file whose ids belong to it
DIRECTION_FIELDS: dict[str, dict[str, str]] = {
    "zh-tr": {"source": "source_zh", "reference": "reference_tr", "direct": "direct_tr", "pivot": "pivot_tr"},
    "tr-zh": {"source": "source_tr", "reference": "reference_zh", "direct": "direct_zh", "pivot": "pivot_zh"},
}
# Access tiers under which FLORES+ text may be sent, once a dated data-use decision is recorded.
FLORES_OK_TIERS = ("paid", "trial_terms_reviewed", "institutional")
KNOWN_TIERS = (*FLORES_OK_TIERS, "free", "unknown")
DATED_DECISION = re.compile(r"\b20\d\d-\d\d-\d\d\b")


@dataclass
class TrustedInventory:
    """Committed team diagnostics (by id), FLORES+ text hashes, and optional trusted candidate hashes."""

    # id -> (source, reference) in the paired-input roles of the item's direction
    diagnostics: dict[str, tuple[str, str]] = field(default_factory=dict)
    flores_hashes: frozenset[str] = frozenset()
    # id -> sha256_text of every hypothesis a verified, non-mock translation run produced for it
    candidates: dict[str, set[str]] | None = None

    def classify(self, item: Mapping[str, Any], direction: str = "zh-tr") -> str:
        fields = DIRECTION_FIELDS[direction]
        texts = [str(item.get(fields[k], "")) for k in ("source", "reference", "direct", "pivot")]
        if any(sha256_text(t) in self.flores_hashes for t in texts if t):
            return RESTRICTED
        committed = self.diagnostics.get(str(item.get("id")))
        if committed is None or committed != (texts[0], texts[1]):
            return RESTRICTED
        if self.candidates is not None:
            allowed = self.candidates.get(str(item["id"]), set())
            if sha256_text(texts[2]) not in allowed or sha256_text(texts[3]) not in allowed:
                return RESTRICTED
        return TEAM

    def is_diagnostic_text_mismatch(self, item: Mapping[str, Any], direction: str = "zh-tr") -> bool:
        """A diagnostic-looking id whose content is not the committed team text (possible disguised FLORES+)."""
        from ch2tr.data.diagnostics import is_diagnostic_id

        return is_diagnostic_id(str(item.get("id"))) and self.classify(item, direction) != TEAM


def load_trusted_inventory(
    diagnostics_files: Iterable[str | Path],
    split_files: Iterable[str | Path] = (),
    direction: str = "zh-tr",
) -> TrustedInventory:
    """Diagnostics keyed by id in the paired-input roles of `direction`.

    The reverse file keeps the primary file's key names with swapped roles (docs/contracts/data.md): `reference_tr`
    is the Turkish source and `source_zh` the Chinese reference. zh-tr takes `diag_*`, tr-zh takes `rev_*`.
    """
    diagnostics: dict[str, tuple[str, str]] = {}
    for path in diagnostics_files:
        for rec in read_jsonl(path):
            rid = str(rec["id"])
            if direction == "zh-tr" and rid.startswith("diag_"):
                diagnostics[rid] = (str(rec["source_zh"]), str(rec["reference_tr"]))
            elif direction == "tr-zh" and rid.startswith("rev_"):
                diagnostics[rid] = (str(rec["reference_tr"]), str(rec["source_zh"]))
    hashes: set[str] = set()
    for path in split_files:
        for rec in read_jsonl(path):
            if str(rec.get("split")) in ("dev", "devtest"):
                hashes.update(str(rec[k]) for k in ("sha256_src", "sha256_ref") if rec.get(k))
    return TrustedInventory(diagnostics=diagnostics, flores_hashes=frozenset(hashes))


def load_candidate_inventory(manifest_paths: Iterable[str | Path], root: str | Path = ".") -> dict[str, set[str]]:
    """Trusted hypothesis hashes per id from translation run manifests (outputs/translations/**/run-manifest.json).

    A manifest counts only when it is a completed, non-mock run over a committed diagnostics file and its
    predictions file still has the SHA-256 the manifest recorded. Anything else raises ValueError.
    """
    root = Path(root)
    out: dict[str, set[str]] = {}
    for mpath in manifest_paths:
        manifest = json.loads(Path(mpath).read_text(encoding="utf-8"))
        name = Path(mpath).as_posix()
        if manifest.get("is_mock") is not False or manifest.get("run_status") != "completed":
            raise ValueError(f"{name}: not a completed, non-mock translation run")
        if not str(manifest.get("input_file", "")).startswith("data/diagnostics/"):
            raise ValueError(f"{name}: input is not a committed team diagnostics file")
        preds = root / str(manifest["predictions_file"])
        if not preds.is_file() or sha256_file(preds) != manifest.get("predictions_sha256"):
            raise ValueError(f"{name}: predictions file missing or changed since the run")
        for rec in read_jsonl(preds):
            out.setdefault(str(rec["id"]), set()).add(sha256_text(str(rec["hypothesis"])))
    return out


def provider_authorization_problems(name: str, cfg: Mapping[str, Any], sees_restricted: bool) -> list[str]:
    """Reasons a live judge must not receive restricted (FLORES+) text. Empty list = authorized.

    `sees_restricted` is the client class constant; when False the judge is routed team diagnostics only and needs
    no FLORES+ authorization (it still needs a recorded data-use decision for those diagnostics).
    """
    if not sees_restricted:
        return []
    problems = []
    decision = str(cfg.get("data_use_decision") or "").strip()
    if not decision or not DATED_DECISION.search(decision):
        problems.append(f"{name}: FLORES+ data-use decision not recorded as '<decision>, <name>, <YYYY-MM-DD>' (Raouf)")
    tier = cfg.get("access_tier")
    if tier not in KNOWN_TIERS:
        problems.append(f"{name}: access_tier must be one of {list(KNOWN_TIERS)} (got {tier!r})")
    elif tier not in FLORES_OK_TIERS:
        problems.append(f"{name}: access_tier '{tier}' may not receive FLORES+ text (allowed: {list(FLORES_OK_TIERS)})")
    return problems
