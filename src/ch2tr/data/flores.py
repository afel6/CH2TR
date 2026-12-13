"""FLORES+ gated data loading, stratification, NTREX-128 listing, and OPUS inventory."""

from __future__ import annotations

import json
import random
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from ch2tr.data.diagnostics import load_diagnostics
from ch2tr.data.leakage import audit_all_pairs, save_leakage_audit
from ch2tr.utils.env import gated_login_note
from ch2tr.utils.hashing import sha256_text, write_json, write_jsonl
from ch2tr.utils.logging import die, get_logger

# FLORES+ dataset config codes (NOT NLLB codes: FLORES+ Simplified Chinese is cmn_Hans, NOT zho_Hans)
FLORES_DATASET_ID = "openlanguagedata/flores_plus"
FLORES_ZH_CONFIG = "cmn_Hans"  # NOT zho_Hans — zho_Hans FAILS load_dataset
FLORES_TR_CONFIG = "tur_Latn"
FLORES_EN_CONFIG = "eng_Latn"
EXPECTED_DEV_N = 997
EXPECTED_DEVTEST_N = 1012
STRATIFY_SEED = 20261214  # review M7: fixed, documented seed for the 250-item devtest sample
OPEN_SUBTITLES_DECISION = (
    "dropped (review M11): Helsinki-NLP/open_subtitles is a loading script, unsupported by datasets>=4; "
    "zh-tr subtitles are checked through the OPUS API only"
)

logger = get_logger(__name__)


def length_tercile_cuts(texts: list[str]) -> tuple[int, int]:
    """Character-length cut points at the 1/3 and 2/3 positions of the sorted lengths (tercile buckets)."""
    lengths = sorted(len(t.strip()) for t in texts)
    if not lengths:
        raise ValueError("No texts to compute length terciles from")
    return lengths[len(lengths) // 3], lengths[2 * len(lengths) // 3]


def _length_bucket(text: str, cuts: tuple[int, int]) -> str:
    n = len(text.strip())
    return "short" if n < cuts[0] else "medium" if n < cuts[1] else "long"


def split_id_rows(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Committable split rows: ids and text hashes only (FLORES+ text stays in gitignored data/raw/)."""
    return [
        {
            "id": r["id"],
            "split": r["split"],
            "sha256_src": sha256_text(r["source_zh"]),
            "sha256_ref": sha256_text(r["reference_tr"]),
        }
        for r in records
    ]


def stratify_devtest(
    records: list[dict[str, Any]],
    sample_n: int = 250,
    seed: int = STRATIFY_SEED,
) -> list[dict[str, Any]]:
    """Stratified sample of devtest balanced across domain/topic and length_bucket."""
    if len(records) < sample_n:
        raise ValueError(f"Cannot sample {sample_n} items from {len(records)} records")

    rng = random.Random(seed)
    buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        key = (str(rec.get("domain", "unknown")), str(rec.get("length_bucket", "medium")))
        buckets[key].append(rec)

    for key in buckets:
        rng.shuffle(buckets[key])

    total = len(records)
    selected: list[dict[str, Any]] = []
    remainders: list[tuple[float, tuple[str, str]]] = []

    for key in sorted(buckets.keys()):
        group = buckets[key]
        exact = sample_n * (len(group) / total)
        take = int(exact)
        selected.extend(group[:take])
        remainders.append((exact - take, key))

    remainders.sort(key=lambda x: (-x[0], x[1]))
    selected_ids = {r["id"] for r in selected}
    for _, key in remainders:
        if len(selected) >= sample_n:
            break
        for rec in buckets[key]:
            if rec["id"] not in selected_ids:
                selected.append(rec)
                selected_ids.add(rec["id"])
                break

    selected.sort(key=lambda r: int(r["flores_id"]))
    return selected[:sample_n]


def load_flores_split(split: str) -> list[dict[str, Any]]:
    """Load aligned FLORES+ cmn_Hans / tur_Latn / eng_Latn split. Fails loudly if gated access is missing."""
    try:
        from datasets import load_dataset  # type: ignore
    except ImportError:
        die("Package 'datasets' is required. Install with: pip install -r requirements/gpu.txt", exit_code=2)

    try:
        zh_ds = load_dataset(FLORES_DATASET_ID, FLORES_ZH_CONFIG, split=split)
        tr_ds = load_dataset(FLORES_DATASET_ID, FLORES_TR_CONFIG, split=split)
        en_ds = load_dataset(FLORES_DATASET_ID, FLORES_EN_CONFIG, split=split)
    except Exception as exc:
        die(
            f"Could not load gated dataset '{FLORES_DATASET_ID}' (configs: {FLORES_ZH_CONFIG}, "
            f"{FLORES_TR_CONFIG}, {FLORES_EN_CONFIG}). Accept the dataset terms on Hugging Face Hub "
            f"(https://huggingface.co/datasets/{FLORES_DATASET_ID}): {gated_login_note(FLORES_DATASET_ID)} "
            f"(stop here, as the BLOCKED.md stop rule says; never handle another person's token). "
            f"Underlying error: {exc}",
            exit_code=2,
        )

    if not (len(zh_ds) == len(tr_ds) == len(en_ds)):
        die(f"FLORES+ {split} length mismatch: zh={len(zh_ds)}, tr={len(tr_ds)}, en={len(en_ds)}", exit_code=2)

    expected = EXPECTED_DEV_N if split == "dev" else EXPECTED_DEVTEST_N
    if len(zh_ds) != expected:
        die(f"FLORES+ {split} count mismatch: expected {expected}, got {len(zh_ds)}", exit_code=2)

    aligned: list[dict[str, Any]] = []
    for zh_row, tr_row, en_row in zip(zh_ds, tr_ds, en_ds):
        if not (zh_row["id"] == tr_row["id"] == en_row["id"]):
            die(
                f"FLORES+ {split} ID alignment mismatch: zh={zh_row['id']}, tr={tr_row['id']}, en={en_row['id']}",
                exit_code=2,
            )
        src_zh = str(zh_row["text"]).strip()
        aligned.append(
            {
                "id": f"flores_{split}_{int(zh_row['id']):04d}",
                "flores_id": int(zh_row["id"]),
                "split": split,
                "source_zh": src_zh,
                "reference_tr": str(tr_row["text"]).strip(),
                "reference_en": str(en_row["text"]).strip(),
                "domain": str(zh_row.get("domain", "unknown")),
                "topic": str(zh_row.get("topic", "unknown")),
                "origin": f"flores_{split}",
            }
        )
    return aligned


def fetch_ntrex_filenames(output_path: str | Path) -> dict[str, Any]:
    """List MicrosoftTranslator/NTREX NTREX-128 directory and save exact zho/tur filenames."""
    url = "https://api.github.com/repos/MicrosoftTranslator/NTREX/contents/NTREX-128"
    req = urllib.request.Request(url, headers={"User-Agent": "ch2tr-data-prep"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        items = json.loads(resp.read().decode("utf-8"))
    names = [i["name"] for i in items if isinstance(i, dict) and "name" in i]
    payload = {
        "repo": "MicrosoftTranslator/NTREX",
        "directory": "NTREX-128",
        "zho_files": sorted(n for n in names if "zho" in n.lower()),
        "tur_files": sorted(n for n in names if "tur" in n.lower()),
        "eng_files": sorted(n for n in names if "eng" in n.lower()),
    }
    write_json(output_path, payload)
    return payload


def fetch_opus_inventory(output_path: str | Path) -> dict[str, Any]:
    """Query the OPUS API for zh-tr corpora; OpenSubtitles is checked here only (None = API unreachable)."""
    opus_url = "https://opus.nlpl.eu/opusapi/?source=zh&target=tr"
    req = urllib.request.Request(opus_url, headers={"User-Agent": "ch2tr-data-prep"})
    corpora_list: list[str] = []
    opus_error: str | None = None
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            corpora_list = sorted({c.get("corpus", "") for c in data.get("corpora", []) if c.get("corpus")})
    except Exception as exc:
        opus_error = str(exc)
        logger.warning("OPUS API query failed (%s); OpenSubtitles availability recorded as unknown", opus_error)

    payload = {
        "source": "zh",
        "target": "tr",
        "opus_api_url": opus_url,
        "corpora": corpora_list,
        "corpus_count": len(corpora_list),
        "opus_api_error": opus_error,
        "open_subtitles_zh_tr_in_opus_api": None if opus_error else "OpenSubtitles" in corpora_list,
        "open_subtitles_decision": OPEN_SUBTITLES_DECISION,
    }
    write_json(output_path, payload)
    return payload


def _diagnostic_rows(diagnostics: list[dict[str, Any]], cuts: tuple[int, int]) -> list[dict[str, Any]]:
    return [
        {
            "id": d["id"],
            "flores_id": -1,
            "split": "diagnostic",
            "source_zh": d["source_zh"],
            "reference_tr": d["reference_tr"],
            "reference_en": "",
            "domain": "diagnostic",
            "topic": d["category"],
            "length_bucket": _length_bucket(d["source_zh"], cuts),
            "origin": "zh_tr_diagnostics",
            "authorship": d["authorship"],
        }
        for d in diagnostics
    ]


def prepare_all(
    raw_dir: str | Path = "data/raw",
    diagnostics_path: str | Path = "data/diagnostics/zh_tr_diagnostics.jsonl",
    leakage_audit_path: str | Path = "data/leakage_audit.json",
    splits_dir: str | Path = "data/splits",
    seed: int = STRATIFY_SEED,
    diagnostics_reverse_path: str | Path = "data/diagnostics/zh_tr_diagnostics_reverse.jsonl",
) -> dict[str, Any]:
    """Run full FLORES+ data prep, stratification and the review-M6 leakage audit."""
    raw_dir, splits_dir = Path(raw_dir), Path(splits_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    splits_dir.mkdir(parents=True, exist_ok=True)

    dev = load_flores_split("dev")
    devtest = load_flores_split("devtest")
    logger.info("Verified FLORES+ counts: dev=%d, devtest=%d", len(dev), len(devtest))
    cuts = length_tercile_cuts([r["source_zh"] for r in devtest])
    dev = [{**r, "length_bucket": _length_bucket(r["source_zh"], cuts)} for r in dev]
    devtest = [{**r, "length_bucket": _length_bucket(r["source_zh"], cuts)} for r in devtest]

    diagnostics = load_diagnostics(diagnostics_path)
    if len(diagnostics) != 50:
        die(f"Expected 50 primary diagnostics in {diagnostics_path}, found {len(diagnostics)}", exit_code=2)
    reverse = load_diagnostics(diagnostics_reverse_path)

    rule = (
        f"domain x length tercile (devtest source_zh chars < {cuts[0]} short, < {cuts[1]} medium, else long); "
        f"proportional largest-remainder allocation; random.Random({seed}); n=250"
    )
    stratified_250 = [{**r, "stratification_rule": rule} for r in stratify_devtest(devtest, sample_n=250, seed=seed)]
    test_300 = stratified_250 + _diagnostic_rows(diagnostics, cuts)
    if len(test_300) != 300:
        die(f"Expected 300 records in test_300, got {len(test_300)}", exit_code=2)

    audit = audit_all_pairs(
        dev=[r["source_zh"] for r in dev],
        devtest=[r["source_zh"] for r in devtest],
        diagnostics=[d["source_zh"] for d in diagnostics],
        diagnostics_reverse=[d["source_zh"] for d in reverse],
    )
    save_leakage_audit(audit, leakage_audit_path)
    if audit["overlaps_found"] != 0:
        die(f"Leakage detected! {audit['overlaps_found']} overlaps found. See {leakage_audit_path}", exit_code=2)

    write_jsonl(raw_dir / "dev_997.jsonl", dev)
    write_jsonl(raw_dir / "devtest_1012.jsonl", devtest)
    write_jsonl(raw_dir / "test_300.jsonl", test_300)

    strata = Counter(f"{r.get('domain', 'unknown')}|{r['length_bucket']}" for r in stratified_250)
    split_manifest = {
        "dev_ids": [r["id"] for r in dev],
        "devtest_ids": [r["id"] for r in devtest],
        "test_300_ids": [r["id"] for r in test_300],
        "counts": {"dev": len(dev), "devtest": len(devtest), "test_300": len(test_300)},
        "stratification": {"seed": seed, "rule": rule, "length_cuts": list(cuts), "strata": dict(sorted(strata.items()))},
    }
    write_json(splits_dir / "split_manifest.json", split_manifest)
    for name, recs in (("dev_997", dev), ("devtest_1012", devtest), ("test_300", test_300)):
        write_jsonl(splits_dir / f"{name}.ids.jsonl", split_id_rows(recs))
    return {"counts": split_manifest["counts"], "leakage_overlaps": audit["overlaps_found"]}
