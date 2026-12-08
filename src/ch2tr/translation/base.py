"""Shared translation runner, language sanity checks, latency stats, and run manifests."""

from __future__ import annotations

import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from ch2tr.schemas.validators import validate_translation_record
from ch2tr.utils.hashing import read_jsonl, sha256_file, write_json, write_jsonl
from ch2tr.utils.logging import die


class TranslatorAdapter(Protocol):
    model_id: str
    revision: str

    def translate_batch(
        self,
        texts: list[str],
        src_lang: str,
        tgt_lang: str,
        num_beams: int = 4,
    ) -> list[str]: ...


def contains_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


# ponytail: tripwire char list, not a full Hans/Hant classifier; swap for opencc if false negatives matter
TRADITIONAL_ONLY_CHARS = frozenset("這們個來說國會為時學後對過還與從麼開關問題")
ZH_TARGET_CODES = ("zh", "zho_Hans")


def traditional_only_chars(text: str) -> set[str]:
    """High-frequency Traditional-only characters found in text (empty for Simplified Chinese)."""
    return set(text) & TRADITIONAL_ONLY_CHARS


def contains_latin(text: str) -> bool:
    return any(("a" <= ch.lower() <= "z") or ch in "çğıİöşüÇĞÖŞÜ" for ch in text)


def is_likely_source_copy(source: str, hypothesis: str, target_lang: str) -> bool:
    """Flag obvious source copying or wrong target script."""
    s = source.strip()
    h = hypothesis.strip()
    if not h or s == h:
        return True
    if target_lang in ("tr", "tur_Latn"):
        return contains_cjk(h) and not contains_latin(h)
    if target_lang in ("zh", "zho_Hans"):
        return not contains_cjk(h)
    return False


def summarize_latencies(latencies: list[float]) -> dict[str, float]:
    if not latencies:
        return {"mean_sec": 0.0, "p50_sec": 0.0, "p95_sec": 0.0, "total_sec": 0.0}
    ordered = sorted(latencies)
    p95_idx = min(len(ordered) - 1, int(0.95 * (len(ordered) - 1)))
    return {
        "mean_sec": round(statistics.mean(ordered), 6),
        "p50_sec": round(statistics.median(ordered), 6),
        "p95_sec": round(ordered[p95_idx], 6),
        "total_sec": round(sum(ordered), 6),
    }


def run_translation_job(
    translator: TranslatorAdapter,
    input_path: str | Path,
    output_dir: str | Path,
    system_name: str,
    pipeline: str,
    direction: str,
    src_lang: str,
    tgt_lang: str,
    pivot_lang: str | None = None,
    hop2_translator: TranslatorAdapter | None = None,
    hop2_src_lang: str | None = None,
    hop2_tgt_lang: str | None = None,
    num_beams: int = 4,
    batch_size: int = 8,
    limit: int | None = None,
) -> dict[str, Any]:
    """Execute direct or pivot translation, validate outputs, save intermediate English, and write manifest."""
    in_path = Path(input_path)
    if not in_path.exists():
        die(f"Input file not found: {in_path}", exit_code=2)

    records = read_jsonl(in_path)
    if limit is not None:
        records = records[:limit]
    if not records:
        die(f"Input file is empty: {in_path}", exit_code=2)

    src_field = "source_zh" if direction == "zh2tr" else "reference_tr"
    sources = [str(r.get(src_field) or r.get("source", "")).strip() for r in records]
    if any(not s for s in sources):
        die(f"Missing non-empty '{src_field}' in {in_path}", exit_code=2)

    predictions: list[dict[str, Any]] = []
    intermediate_rows: list[dict[str, Any]] = []
    latencies: list[float] = []
    source_copy_flags = 0

    for start in range(0, len(records), batch_size):
        batch_recs = records[start : start + batch_size]
        batch_src = sources[start : start + batch_size]
        t0 = time.perf_counter()

        if pipeline == "direct":
            hyps = translator.translate_batch(batch_src, src_lang=src_lang, tgt_lang=tgt_lang, num_beams=num_beams)
            inters: list[str | None] = [None] * len(hyps)
        elif pipeline == "pivot":
            if not pivot_lang:
                die("Pivot pipeline requires pivot_lang", exit_code=2)
            mid_en = translator.translate_batch(batch_src, src_lang=src_lang, tgt_lang=pivot_lang, num_beams=num_beams)
            second = hop2_translator or translator
            h2_src = hop2_src_lang or pivot_lang
            h2_tgt = hop2_tgt_lang or tgt_lang
            hyps = second.translate_batch(mid_en, src_lang=h2_src, tgt_lang=h2_tgt, num_beams=num_beams)
            inters = list(mid_en)
        else:
            die(f"Unknown pipeline type: {pipeline}", exit_code=2)

        elapsed = time.perf_counter() - t0
        per_item = elapsed / max(1, len(batch_recs))

        if len(hyps) != len(batch_recs):
            die(f"Translator returned {len(hyps)} outputs for {len(batch_recs)} inputs", exit_code=2)

        for rec, src_txt, hyp_txt, inter_txt in zip(batch_recs, batch_src, hyps, inters):
            hyp_clean = str(hyp_txt).strip()
            if not hyp_clean:
                die(f"Empty translation produced for id={rec.get('id')}", exit_code=2)
            if tgt_lang in ZH_TARGET_CODES and (trad := traditional_only_chars(hyp_clean)):
                die(
                    f"Output for id={rec.get('id')} is not Simplified Chinese (Traditional-only: {''.join(sorted(trad))}); "
                    "stop and report (check the >>cmn_Hans<< target token / model language code)",
                    exit_code=2,
                )
            if is_likely_source_copy(src_txt, hyp_clean, tgt_lang):
                source_copy_flags += 1
            latencies.append(per_item)
            pred_row: dict[str, Any] = {
                "id": str(rec["id"]),
                "system": system_name,
                "direction": direction,
                "hypothesis": hyp_clean,  # no source/reference text in outputs (FLORES+ terms)
                "num_beams": num_beams,
                "latency_sec": round(per_item, 6),
            }
            if pipeline == "pivot":
                inter_clean = str(inter_txt or "").strip()
                if not inter_clean:
                    die(f"Empty intermediate English produced for id={rec.get('id')}", exit_code=2)
                pred_row["intermediate_en"] = inter_clean
                intermediate_rows.append(
                    {
                        "id": str(rec["id"]),
                        "system": system_name,
                        "direction": direction,
                        "intermediate_en": inter_clean,
                    }
                )
            errs = validate_translation_record(pred_row, require_intermediate_en=(pipeline == "pivot"))
            if errs:
                die(f"Invalid translation record for id={rec.get('id')}: {'; '.join(errs)}", exit_code=2)
            predictions.append(pred_row)

    out_root = Path(output_dir)
    sys_dir = out_root / system_name
    sys_dir.mkdir(parents=True, exist_ok=True)
    pred_path = sys_dir / f"predictions_beam{num_beams}.jsonl"
    write_jsonl(pred_path, predictions)

    inter_path: Path | None = None
    if pipeline == "pivot":
        inter_path = out_root / f"{system_name}_intermediate_en.jsonl"
        write_jsonl(inter_path, intermediate_rows)

    manifest = {
        "system": system_name,
        "model_id": translator.model_id,
        "hop2_model_id": hop2_translator.model_id if hop2_translator else None,
        "revision": translator.revision,
        "pipeline": pipeline,
        "direction": direction,
        "decoding": {"num_beams": num_beams, "batch_size": batch_size},
        "input_file": str(in_path.as_posix()),
        "input_sha256": sha256_file(in_path),
        "predictions_file": str(pred_path.as_posix()),
        "intermediate_en_file": str(inter_path.as_posix()) if inter_path else None,
        "num_inputs": len(records),
        "num_outputs": len(predictions),
        "empty_outputs": 0,
        "source_copy_flags": source_copy_flags,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "latency_summary": summarize_latencies(latencies),
    }
    write_json(sys_dir / "run-manifest.json", manifest)
    return manifest


class MockTranslator:
    """Deterministic offline translator for smoke tests (never downloads weights)."""

    def __init__(self, model_id: str = "mock/offline-translator", revision: str = "mock") -> None:
        self.model_id = model_id
        self.revision = revision

    def translate_batch(
        self,
        texts: list[str],
        src_lang: str,
        tgt_lang: str,
        num_beams: int = 4,
    ) -> list[str]:
        out: list[str] = []
        for idx, t in enumerate(texts):
            if tgt_lang in ("en", "eng_Latn"):
                out.append(f"English pivot mock translation {idx + 1} (len={len(t)})")
            elif tgt_lang in ("zh", "zho_Hans"):
                out.append(f"中文模拟翻译第{idx + 1}句")
            else:
                out.append(f"Türkçe örnek çeviri {idx + 1} (beam={num_beams})")
        return out
