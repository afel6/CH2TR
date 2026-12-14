"""Shared translation runner, language sanity checks, latency stats, run isolation, and manifests."""

from __future__ import annotations

import json
import re
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from ch2tr.schemas.validators import validate_translation_record
from ch2tr.utils.hashing import read_jsonl, sha256_file, write_json, write_jsonl
from ch2tr.utils.logging import die

VALID_DIRECTIONS = ("zh2tr", "tr2zh")
VALID_PIPELINES = ("direct", "pivot")
REPO_ROOT = Path(__file__).resolve().parents[3]
# Error prefixes for run artefacts that are git-ignored and so absent on a fresh clone.
MISSING_PREDICTIONS = "Predictions file missing"
MISSING_INTERMEDIATE = "Intermediate English file missing"
DEFAULT_DECODING_PRESETS_PATH = REPO_ROOT / "configs" / "decoding" / "presets.json"


def _portable_path(path: Path) -> str:
    """Return a repo-relative POSIX path when inside REPO_ROOT, avoiding workstation absolute paths."""
    try:
        rel = path.resolve().relative_to(REPO_ROOT.resolve())
        return rel.as_posix()
    except ValueError:
        return path.as_posix()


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


def is_likely_wrong_english_pivot(text: str) -> bool:
    """Flag intermediate English outputs that look non-Latin/CJK-only or empty."""
    cleaned = text.strip()
    if not cleaned:
        return True
    return contains_cjk(cleaned) and not contains_latin(cleaned)


def load_decoding_presets(path: str | Path | None = None) -> dict[str, dict[str, Any]]:
    """Load decoding presets from configs/decoding/presets.json."""
    preset_path = Path(path) if path is not None else DEFAULT_DECODING_PRESETS_PATH
    if not preset_path.exists():
        die(f"Decoding presets file not found: {preset_path}", exit_code=2)
    try:
        data = json.loads(preset_path.read_text(encoding="utf-8"))
    except Exception as exc:
        die(f"Invalid JSON in decoding presets file {preset_path}: {exc}", exit_code=2)
    if not isinstance(data, dict) or not data:
        die(f"Decoding presets file {preset_path} must contain a non-empty JSON object", exit_code=2)
    return data


def resolve_decoding_config(
    preset: str | None = None,
    num_beams: int | None = None,
    max_new_tokens: int | None = None,
    presets_path: str | Path | None = None,
) -> dict[str, Any]:
    """Resolve deterministic decoding parameters from presets.json plus optional CLI overrides."""
    presets = load_decoding_presets(presets_path)
    chosen_preset = preset
    if chosen_preset is not None:
        if chosen_preset not in presets:
            die(
                f"Unknown decoding preset {chosen_preset!r}; expected one of {sorted(presets)}",
                exit_code=2,
            )
        base_cfg = dict(presets[chosen_preset])
    else:
        default_key = "beam" if "beam" in presets else next(iter(presets))
        base_cfg = dict(presets[default_key])

    resolved_beams = base_cfg.get("num_beams", 4) if num_beams is None else num_beams
    resolved_max_tokens = base_cfg.get("max_new_tokens", 512) if max_new_tokens is None else max_new_tokens
    do_sample = bool(base_cfg.get("do_sample", False))

    if not isinstance(resolved_beams, int) or isinstance(resolved_beams, bool) or resolved_beams < 1:
        die(f"Invalid num_beams={resolved_beams!r}; must be a positive integer (>= 1)", exit_code=2)
    if not isinstance(resolved_max_tokens, int) or isinstance(resolved_max_tokens, bool) or resolved_max_tokens < 1:
        die(f"Invalid max_new_tokens={resolved_max_tokens!r}; must be a positive integer (>= 1)", exit_code=2)
    if do_sample:
        die("Stochastic decoding (do_sample=true) is disallowed under the frozen CH2TR protocol", exit_code=2)

    if chosen_preset is None:
        for name, cfg in presets.items():
            if cfg.get("num_beams") == resolved_beams and cfg.get("max_new_tokens") == resolved_max_tokens:
                chosen_preset = name
                break

    return {
        "preset": chosen_preset or f"custom_beam{resolved_beams}",
        "num_beams": resolved_beams,
        "do_sample": False,
        "max_new_tokens": resolved_max_tokens,
    }


def _percentile_95(ordered: list[float]) -> float:
    if not ordered:
        return 0.0
    p95_idx = min(len(ordered) - 1, int(0.95 * (len(ordered) - 1)))
    return ordered[p95_idx]


def summarize_latencies(
    latencies: list[float],
    batch_size: int = 1,
    batch_elapsed_secs: list[float] | None = None,
    hop1_total_sec: float | None = None,
    hop2_total_sec: float | None = None,
) -> dict[str, Any]:
    """Summarize timing honestly, distinguishing true batch_size=1 latency from batch-amortized time."""
    is_individual = batch_size == 1
    methodology = (
        "per_sentence_batch_size_1"
        if is_individual
        else "batch_amortized_not_individual_sentence_latency"
    )
    if not latencies:
        summary: dict[str, Any] = {
            "mean_sec": 0.0,
            "p50_sec": 0.0,
            "p95_sec": 0.0,
            "total_sec": 0.0,
            "amortized_sec_per_sentence": 0.0,
            "throughput_sentences_per_sec": 0.0,
            "batch_size": batch_size,
            "is_individual_sentence_latency": is_individual,
            "timing_methodology": methodology,
        }
        return summary

    ordered = sorted(latencies)
    total_sec = sum(batch_elapsed_secs) if batch_elapsed_secs is not None else sum(ordered)
    amortized = total_sec / len(ordered)
    throughput = (len(ordered) / total_sec) if total_sec > 0 else 0.0

    summary = {
        "mean_sec": round(statistics.mean(ordered), 6),
        "p50_sec": round(statistics.median(ordered), 6),
        "p95_sec": round(_percentile_95(ordered), 6),
        "total_sec": round(total_sec, 6),
        "amortized_sec_per_sentence": round(amortized, 6),
        "throughput_sentences_per_sec": round(throughput, 4),
        "batch_size": batch_size,
        "is_individual_sentence_latency": is_individual,
        "timing_methodology": methodology,
    }
    if batch_elapsed_secs:
        ordered_batches = sorted(batch_elapsed_secs)
        summary["num_batches"] = len(ordered_batches)
        summary["batch_elapsed_sec_mean"] = round(statistics.mean(ordered_batches), 6)
        summary["batch_elapsed_sec_p50"] = round(statistics.median(ordered_batches), 6)
        summary["batch_elapsed_sec_p95"] = round(_percentile_95(ordered_batches), 6)
    if hop1_total_sec is not None:
        summary["hop1_total_sec"] = round(hop1_total_sec, 6)
    if hop2_total_sec is not None:
        summary["hop2_total_sec"] = round(hop2_total_sec, 6)
    if not is_individual:
        summary["note"] = (
            "Computed from batch wall-clock time divided by batch size (amortized time per sentence), "
            "not independently measured single-sentence latency. Measure true per-sentence P50/P95 with batch_size=1."
        )
    return summary


def _uses_cuda(*translators: TranslatorAdapter | None) -> bool:
    for tr in translators:
        if tr is None:
            continue
        dev = str(getattr(tr, "device", "") or "")
        if dev.startswith("cuda"):
            return True
    return False


def _sync_cuda(*translators: TranslatorAdapter | None) -> None:
    if not _uses_cuda(*translators):
        return
    try:
        import torch  # type: ignore

        if torch.cuda.is_available():
            torch.cuda.synchronize()
    except ImportError:
        return


def _reset_cuda_peak_memory(*translators: TranslatorAdapter | None) -> None:
    if not _uses_cuda(*translators):
        return
    try:
        import torch  # type: ignore

        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
    except ImportError:
        return


def _collect_cuda_memory_mb(*translators: TranslatorAdapter | None) -> dict[str, float] | None:
    if not _uses_cuda(*translators):
        return None
    try:
        import torch  # type: ignore

        if not torch.cuda.is_available():
            return None
        mib = 1024.0 * 1024.0
        props = torch.cuda.get_device_properties(0)
        return {
            "allocated_mb": round(torch.cuda.memory_allocated() / mib, 2),
            "reserved_mb": round(torch.cuda.memory_reserved() / mib, 2),
            "peak_allocated_mb": round(torch.cuda.max_memory_allocated() / mib, 2),
            "peak_reserved_mb": round(torch.cuda.max_memory_reserved() / mib, 2),
            "total_vram_mb": round(props.total_memory / mib, 2),
        }
    except ImportError:
        return None


def _collect_runtime_environment(*translators: TranslatorAdapter | None) -> dict[str, Any]:
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    env: dict[str, Any] = {
        "python_version": py_ver,
        "torch_version": None,
        "cuda_version": None,
        "transformers_version": None,
        "gpu_device": None,
        "gpu_capability": None,
    }
    try:
        import transformers  # type: ignore

        env["transformers_version"] = str(getattr(transformers, "__version__", "unknown"))
    except ImportError:
        pass
    try:
        import torch  # type: ignore

        env["torch_version"] = str(getattr(torch, "__version__", "unknown"))
        env["cuda_version"] = getattr(getattr(torch, "version", None), "cuda", None)
        if _uses_cuda(*translators) and torch.cuda.is_available():
            env["gpu_device"] = str(torch.cuda.get_device_name(0))
            major, minor = torch.cuda.get_device_capability(0)
            env["gpu_capability"] = f"sm_{major}{minor}"
    except ImportError:
        pass
    return env


def _sanitize_slug(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", raw.strip()).strip("._-")
    return cleaned or "dataset"


def _resolve_isolated_run_dir(
    sys_dir: Path,
    dataset_slug: str,
    num_beams: int,
    input_sha256: str,
    run_id: str | None,
    overwrite: bool,
) -> Path:
    """Return a non-overwriting run directory isolated by system, dataset, and decoding."""
    base_name = f"beam{num_beams}_{_sanitize_slug(run_id)}" if run_id else f"beam{num_beams}"
    candidate = sys_dir / dataset_slug / base_name
    manifest_file = candidate / "run-manifest.json"
    if overwrite or not manifest_file.exists():
        return candidate

    # Existing run detected: disambiguate instead of silently overwriting prior artifacts.
    hashed = sys_dir / dataset_slug / f"{base_name}_{input_sha256[:8]}"
    if not (hashed / "run-manifest.json").exists():
        return hashed
    suffix = 2
    while True:
        numbered = sys_dir / dataset_slug / f"{base_name}_{input_sha256[:8]}_r{suffix}"
        if not (numbered / "run-manifest.json").exists():
            return numbered
        suffix += 1


def _update_runs_index(sys_dir: Path, manifest: dict[str, Any]) -> None:
    """Maintain a per-system index of all isolated runs so none are lost or forgotten."""
    index_path = sys_dir / "runs_index.json"
    existing: list[dict[str, Any]] = []
    if index_path.exists():
        try:
            loaded = json.loads(index_path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                existing = loaded
        except Exception:
            existing = []
    entry = {
        "system": manifest["system"],
        "direction": manifest["direction"],
        "dataset_id": manifest["dataset_id"],
        "num_beams": manifest["decoding"]["num_beams"],
        "run_dir": manifest["run_dir"],
        "manifest_file": manifest["manifest_file"],
        "predictions_file": manifest["predictions_file"],
        "predictions_sha256": manifest["predictions_sha256"],
        "intermediate_en_file": manifest["intermediate_en_file"],
        "intermediate_en_sha256": manifest["intermediate_en_sha256"],
        "input_sha256": manifest["input_sha256"],
        "num_outputs": manifest["num_outputs"],
        "is_mock": manifest["is_mock"],
        "run_status": manifest["run_status"],
        "timestamp_utc": manifest["timestamp_utc"],
    }
    existing = [e for e in existing if e.get("run_dir") != entry["run_dir"]]
    existing.append(entry)
    write_json(index_path, existing)


def _merge_truncation_stats(*translators: TranslatorAdapter | None) -> dict[str, int]:
    in_trunc = 0
    out_hits = 0
    seen: set[int] = set()
    for tr in translators:
        if tr is None or id(tr) in seen:
            continue
        seen.add(id(tr))
        getter = getattr(tr, "get_run_stats", None)
        if callable(getter):
            stats = getter()
            in_trunc += int(stats.get("input_truncations", 0))
            out_hits += int(stats.get("output_max_token_hits", 0))
    return {"input_truncations": in_trunc, "output_max_token_hits": out_hits}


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
    dataset_id: str | None = None,
    run_id: str | None = None,
    max_new_tokens: int = 512,
    preset: str | None = None,
    warmup_batches: int = 0,
    overwrite: bool = False,
    write_legacy_aliases: bool = True,
) -> dict[str, Any]:
    """Execute direct or pivot translation, validate outputs, isolate artifacts, and write manifest."""
    if pipeline not in VALID_PIPELINES:
        die(f"Unknown pipeline type: {pipeline!r} (expected one of {VALID_PIPELINES})", exit_code=2)
    if direction not in VALID_DIRECTIONS:
        die(f"Invalid direction: {direction!r} (expected one of {VALID_DIRECTIONS})", exit_code=2)
    if not isinstance(num_beams, int) or isinstance(num_beams, bool) or num_beams < 1:
        die(f"Invalid num_beams={num_beams!r}; must be a positive integer (>= 1)", exit_code=2)
    if not isinstance(batch_size, int) or isinstance(batch_size, bool) or batch_size < 1:
        die(f"Invalid batch_size={batch_size!r}; must be a positive integer (>= 1)", exit_code=2)
    if limit is not None and (not isinstance(limit, int) or isinstance(limit, bool) or limit < 1):
        die(f"Invalid limit={limit!r}; must be a positive integer (>= 1)", exit_code=2)
    if not isinstance(warmup_batches, int) or isinstance(warmup_batches, bool) or warmup_batches < 0:
        die(f"Invalid warmup_batches={warmup_batches!r}; must be a non-negative integer", exit_code=2)
    if pipeline == "pivot" and not pivot_lang:
        die("Pivot pipeline requires pivot_lang", exit_code=2)

    in_path = Path(input_path)
    if not in_path.exists():
        die(f"Input file not found: {in_path}", exit_code=2)

    records = read_jsonl(in_path)
    if limit is not None:
        records = records[:limit]
    if not records:
        die(f"Input file is empty: {in_path}", exit_code=2)

    seen_ids: set[str] = set()
    ordered_ids: list[str] = []
    for idx, rec in enumerate(records, start=1):
        raw_id = rec.get("id")
        if raw_id is None or not str(raw_id).strip():
            die(f"Missing or empty 'id' at record #{idx} in {in_path}", exit_code=2)
        rid = str(raw_id).strip()
        if rid in seen_ids:
            die(f"Duplicate input id '{rid}' in {in_path}", exit_code=2)
        seen_ids.add(rid)
        ordered_ids.append(rid)

    src_field = "source_zh" if direction == "zh2tr" else "reference_tr"
    sources = [str(r.get(src_field) or r.get("source", "")).strip() for r in records]
    if any(not s for s in sources):
        die(f"Missing non-empty '{src_field}' in {in_path}", exit_code=2)

    second = hop2_translator or translator
    h2_src = hop2_src_lang or (pivot_lang or "")
    h2_tgt = hop2_tgt_lang or tgt_lang

    # Optional warm-up iterations excluded from reported inference latency and peak VRAM.
    warmup_sec = 0.0
    if warmup_batches > 0:
        warm_src = sources[: min(batch_size, len(sources))]
        _sync_cuda(translator, hop2_translator)
        w0 = time.perf_counter()
        for _ in range(warmup_batches):
            if pipeline == "direct":
                translator.translate_batch(warm_src, src_lang=src_lang, tgt_lang=tgt_lang, num_beams=num_beams)
            else:
                warm_mid = translator.translate_batch(
                    warm_src, src_lang=src_lang, tgt_lang=str(pivot_lang), num_beams=num_beams
                )
                second.translate_batch(warm_mid, src_lang=h2_src, tgt_lang=h2_tgt, num_beams=num_beams)
        _sync_cuda(translator, hop2_translator)
        warmup_sec = time.perf_counter() - w0

    for tr in (translator, hop2_translator):
        resetter = getattr(tr, "reset_run_stats", None)
        if callable(resetter):
            resetter()
    _reset_cuda_peak_memory(translator, hop2_translator)

    predictions: list[dict[str, Any]] = []
    intermediate_rows: list[dict[str, Any]] = []
    latencies: list[float] = []
    batch_elapsed_secs: list[float] = []
    hop1_total_sec = 0.0
    hop2_total_sec = 0.0
    source_copy_flags = 0
    intermediate_en_script_flags = 0

    for start in range(0, len(records), batch_size):
        batch_recs = records[start : start + batch_size]
        batch_ids = ordered_ids[start : start + batch_size]
        batch_src = sources[start : start + batch_size]

        _sync_cuda(translator, hop2_translator)
        t0 = time.perf_counter()

        if pipeline == "direct":
            hyps = translator.translate_batch(batch_src, src_lang=src_lang, tgt_lang=tgt_lang, num_beams=num_beams)
            inters: list[str | None] = [None] * len(hyps)
        else:
            t_h1 = time.perf_counter()
            mid_en = translator.translate_batch(
                batch_src, src_lang=src_lang, tgt_lang=str(pivot_lang), num_beams=num_beams
            )
            _sync_cuda(translator)
            hop1_total_sec += time.perf_counter() - t_h1

            if len(mid_en) != len(batch_recs):
                die(
                    f"Hop-1 translator returned {len(mid_en)} intermediate outputs for {len(batch_recs)} inputs",
                    exit_code=2,
                )
            for rid, mid_txt in zip(batch_ids, mid_en):
                if not str(mid_txt or "").strip():
                    die(f"Empty intermediate English produced for id={rid}", exit_code=2)

            t_h2 = time.perf_counter()
            hyps = second.translate_batch(mid_en, src_lang=h2_src, tgt_lang=h2_tgt, num_beams=num_beams)
            _sync_cuda(second)
            hop2_total_sec += time.perf_counter() - t_h2
            inters = list(mid_en)

        _sync_cuda(translator, hop2_translator)
        elapsed = time.perf_counter() - t0
        batch_elapsed_secs.append(elapsed)
        per_item = elapsed / max(1, len(batch_recs))

        if len(hyps) != len(batch_recs):
            die(f"Translator returned {len(hyps)} outputs for {len(batch_recs)} inputs", exit_code=2)

        for rid, src_txt, hyp_txt, inter_txt in zip(batch_ids, batch_src, hyps, inters):
            hyp_clean = str(hyp_txt).strip()
            if not hyp_clean:
                die(f"Empty translation produced for id={rid}", exit_code=2)
            if tgt_lang in ZH_TARGET_CODES and (trad := traditional_only_chars(hyp_clean)):
                die(
                    f"Output for id={rid} is not Simplified Chinese (Traditional-only: {''.join(sorted(trad))}); "
                    "stop and report (check the >>cmn_Hans<< target token / model language code)",
                    exit_code=2,
                )
            if is_likely_source_copy(src_txt, hyp_clean, tgt_lang):
                source_copy_flags += 1
            latencies.append(per_item)
            pred_row: dict[str, Any] = {
                "id": rid,
                "system": system_name,
                "direction": direction,
                "hypothesis": hyp_clean,  # no source/reference text in outputs (FLORES+ terms)
                "num_beams": num_beams,
                "latency_sec": round(per_item, 6),
            }
            if pipeline == "pivot":
                inter_clean = str(inter_txt or "").strip()
                if not inter_clean:
                    die(f"Empty intermediate English produced for id={rid}", exit_code=2)
                if is_likely_wrong_english_pivot(inter_clean):
                    intermediate_en_script_flags += 1
                pred_row["intermediate_en"] = inter_clean
                intermediate_rows.append(
                    {
                        "id": rid,
                        "system": system_name,
                        "direction": direction,
                        "intermediate_en": inter_clean,
                    }
                )
            errs = validate_translation_record(pred_row, require_intermediate_en=(pipeline == "pivot"))
            if errs:
                die(f"Invalid translation record for id={rid}: {'; '.join(errs)}", exit_code=2)
            predictions.append(pred_row)

    # Strict 1-to-1 ordering & alignment post-check.
    if [p["id"] for p in predictions] != ordered_ids:
        die("Output prediction IDs do not match input IDs in exact order", exit_code=2)
    if pipeline == "pivot" and [r["id"] for r in intermediate_rows] != ordered_ids:
        die("Intermediate English IDs do not match input IDs in exact order", exit_code=2)

    input_hash = sha256_file(in_path)
    dataset_slug = _sanitize_slug(dataset_id if dataset_id else in_path.stem)

    out_root = Path(output_dir)
    sys_dir = out_root / system_name
    run_dir = _resolve_isolated_run_dir(
        sys_dir=sys_dir,
        dataset_slug=dataset_slug,
        num_beams=num_beams,
        input_sha256=input_hash,
        run_id=run_id,
        overwrite=overwrite,
    )
    run_dir.mkdir(parents=True, exist_ok=True)

    pred_path = run_dir / "predictions.jsonl"
    write_jsonl(pred_path, predictions)
    pred_sha256 = sha256_file(pred_path)

    inter_path: Path | None = None
    inter_sha256: str | None = None
    if pipeline == "pivot":
        inter_path = run_dir / "intermediate_en.jsonl"
        write_jsonl(inter_path, intermediate_rows)
        inter_sha256 = sha256_file(inter_path)

    # Backward-compatible legacy alias paths (always latest run for single-run scripts/tests).
    legacy_pred_path: Path | None = None
    legacy_inter_path: Path | None = None
    if write_legacy_aliases:
        sys_dir.mkdir(parents=True, exist_ok=True)
        legacy_pred_path = sys_dir / f"predictions_beam{num_beams}.jsonl"
        write_jsonl(legacy_pred_path, predictions)
        if pipeline == "pivot":
            legacy_inter_path = out_root / f"{system_name}_intermediate_en.jsonl"
            write_jsonl(legacy_inter_path, intermediate_rows)

    is_mock = bool(isinstance(translator, MockTranslator) or getattr(translator, "is_mock", False))
    if hop2_translator is not None and (
        isinstance(hop2_translator, MockTranslator) or getattr(hop2_translator, "is_mock", False)
    ):
        is_mock = True

    device_str = str(getattr(translator, "device", "mock" if is_mock else "unknown"))
    precision_str = str(getattr(translator, "precision", "mock" if is_mock else "unknown"))
    init_time_sec = float(getattr(translator, "init_time_sec", 0.0) or 0.0)
    if hop2_translator is not None and hop2_translator is not translator:
        init_time_sec += float(getattr(hop2_translator, "init_time_sec", 0.0) or 0.0)

    manifest_path = run_dir / "run-manifest.json"
    manifest: dict[str, Any] = {
        "system": system_name,
        "dataset_id": dataset_slug,
        "model_id": translator.model_id,
        "revision": translator.revision,
        "tokenizer_revision": getattr(translator, "tokenizer_revision", translator.revision),
        "hop2_model_id": hop2_translator.model_id if hop2_translator else None,
        "hop2_revision": hop2_translator.revision if hop2_translator else None,
        "hop2_tokenizer_revision": (
            getattr(hop2_translator, "tokenizer_revision", hop2_translator.revision) if hop2_translator else None
        ),
        "target_token": getattr(hop2_translator or translator, "target_token", None),
        "pipeline": pipeline,
        "direction": direction,
        "languages": {
            "src_lang": src_lang,
            "pivot_lang": pivot_lang,
            "tgt_lang": tgt_lang,
            "hop2_src_lang": h2_src if pipeline == "pivot" else None,
            "hop2_tgt_lang": h2_tgt if pipeline == "pivot" else None,
        },
        "decoding": {
            "preset": preset or ("greedy" if num_beams == 1 else f"beam{num_beams}"),
            "num_beams": num_beams,
            "do_sample": False,
            "max_new_tokens": int(getattr(translator, "max_new_tokens", max_new_tokens)),
            "batch_size": batch_size,
        },
        "device": device_str,
        "precision": precision_str,
        "is_mock": is_mock,
        "run_status": "mock_smoke" if is_mock else "completed",
        "run_dir": _portable_path(run_dir),
        "manifest_file": _portable_path(manifest_path),
        "input_file": _portable_path(in_path),
        "input_sha256": input_hash,
        "predictions_file": _portable_path(pred_path),
        "predictions_sha256": pred_sha256,
        "intermediate_en_file": _portable_path(inter_path) if inter_path else None,
        "intermediate_en_sha256": inter_sha256,
        "legacy_predictions_file": _portable_path(legacy_pred_path) if legacy_pred_path else None,
        "legacy_intermediate_en_file": _portable_path(legacy_inter_path) if legacy_inter_path else None,
        "num_inputs": len(records),
        "num_outputs": len(predictions),
        "empty_outputs": 0,
        "source_copy_flags": source_copy_flags,
        "intermediate_en_script_flags": intermediate_en_script_flags if pipeline == "pivot" else 0,
        "truncation_summary": _merge_truncation_stats(translator, hop2_translator),
        "init_time_sec": round(init_time_sec, 6),
        "warmup_batches": warmup_batches,
        "warmup_sec": round(warmup_sec, 6),
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "latency_summary": summarize_latencies(
            latencies,
            batch_size=batch_size,
            batch_elapsed_secs=batch_elapsed_secs,
            hop1_total_sec=hop1_total_sec if pipeline == "pivot" else None,
            hop2_total_sec=hop2_total_sec if pipeline == "pivot" else None,
        ),
        "gpu_memory_mb": _collect_cuda_memory_mb(translator, hop2_translator),
        "environment": _collect_runtime_environment(translator, hop2_translator),
    }

    write_json(manifest_path, manifest)
    _update_runs_index(sys_dir, manifest)
    if write_legacy_aliases:
        write_json(sys_dir / "run-manifest.json", manifest)

    return manifest


def verify_translation_run(
    run_dir_or_manifest: str | Path,
    input_path: str | Path | None = None,
    allow_mock: bool = True,
) -> list[str]:
    """Verify integrity, hashes, schema, ID alignment, and non-leakage of a translation run."""
    errors: list[str] = []
    target = Path(run_dir_or_manifest)
    manifest_path = target / "run-manifest.json" if target.is_dir() else target
    if not manifest_path.exists():
        return [f"Manifest not found: {manifest_path}"]

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"Invalid JSON in manifest {manifest_path}: {exc}"]

    if not allow_mock and (manifest.get("is_mock", False) or manifest.get("run_status") != "completed"):
        is_mock_str = str(bool(manifest.get("is_mock", False))).lower()
        errors.append(
            f"Run manifest is not a genuine completed run (is_mock={is_mock_str}, run_status={manifest.get('run_status')!r})"
        )
    if manifest.get("empty_outputs", 0) != 0:
        errors.append(f"Manifest reports non-zero empty_outputs={manifest.get('empty_outputs')}")

    def _resolve_artifact(raw_path: str) -> Path:
        p = Path(raw_path)
        if p.exists() or p.is_absolute():
            return p
        repo_p = REPO_ROOT / p
        return repo_p if repo_p.exists() else p

    if manifest.get("num_outputs") != manifest.get("num_inputs"):
        errors.append(f"Manifest num_outputs {manifest.get('num_outputs')} != num_inputs {manifest.get('num_inputs')}")

    # A missing predictions file (git-ignored, so absent on a fresh clone) is reported, and every check that does not
    # need the predictions still runs, so the error list never hides another problem.
    pred_file = _resolve_artifact(str(manifest.get("predictions_file", "")))
    preds_missing = not pred_file.exists()
    preds: list[dict[str, Any]] = []
    if preds_missing:
        errors.append(f"{MISSING_PREDICTIONS}: {pred_file}")
    else:
        expected_pred_sha = manifest.get("predictions_sha256")
        if expected_pred_sha and sha256_file(pred_file) != expected_pred_sha:
            errors.append(f"SHA-256 mismatch for predictions file: {pred_file}")
        preds = read_jsonl(pred_file)
        if len(preds) != manifest.get("num_outputs"):
            errors.append(f"Predictions count {len(preds)} != manifest num_outputs {manifest.get('num_outputs')}")

    is_pivot = manifest.get("pipeline") == "pivot"
    seen_ids: set[str] = set()
    pred_ids: list[str] = []
    for idx, row in enumerate(preds, start=1):
        rec_errs = validate_translation_record(row, require_intermediate_en=is_pivot)
        if rec_errs:
            errors.append(f"Prediction row #{idx}: {'; '.join(rec_errs)}")
        for forbidden in ("source", "source_zh", "reference_tr", "reference_en"):
            if forbidden in row:
                errors.append(f"Prediction row #{idx} contains forbidden field '{forbidden}'")
        rid = str(row.get("id", ""))
        if rid in seen_ids:
            errors.append(f"Duplicate prediction id '{rid}'")
        seen_ids.add(rid)
        pred_ids.append(rid)

    if is_pivot:
        inter_raw = manifest.get("intermediate_en_file")
        if not inter_raw:
            errors.append("Pivot manifest missing intermediate_en_file")
        else:
            inter_file = _resolve_artifact(str(inter_raw))
            if not inter_file.exists():
                errors.append(f"{MISSING_INTERMEDIATE}: {inter_file}")
            else:
                expected_inter_sha = manifest.get("intermediate_en_sha256")
                if expected_inter_sha and sha256_file(inter_file) != expected_inter_sha:
                    errors.append(f"SHA-256 mismatch for intermediate English file: {inter_file}")
            if inter_file.exists() and preds_missing:
                n_inter = len(read_jsonl(inter_file))
                if n_inter != manifest.get("num_outputs"):
                    errors.append(
                        f"Intermediate English count {n_inter} != manifest num_outputs {manifest.get('num_outputs')}"
                    )
            elif inter_file.exists():
                inter_rows = read_jsonl(inter_file)
                inter_ids = [str(r.get("id", "")) for r in inter_rows]
                if inter_ids != pred_ids:
                    errors.append("Intermediate English IDs do not match prediction IDs in order")
                for idx, (pr, ir) in enumerate(zip(preds, inter_rows), start=1):
                    if str(ir.get("intermediate_en", "")).strip() != str(pr.get("intermediate_en", "")).strip():
                        errors.append(f"Intermediate English text mismatch at row #{idx} (id={pr.get('id')})")

    if input_path is not None:
        in_p = Path(input_path)
        if not in_p.exists():
            errors.append(f"Provided input_path does not exist: {in_p}")
        else:
            expected_in_sha = manifest.get("input_sha256")
            if expected_in_sha and sha256_file(in_p) != expected_in_sha:
                errors.append(f"Input file SHA-256 does not match manifest input_sha256: {in_p}")
            in_records = read_jsonl(in_p)[: manifest.get("num_inputs", len(preds))]
            if preds_missing:
                if len(in_records) != manifest.get("num_inputs"):
                    errors.append(
                        f"Input file has {len(in_records)} record(s) < manifest num_inputs {manifest.get('num_inputs')}"
                    )
            else:
                in_ids = [str(r.get("id", "")) for r in in_records]
                if pred_ids != in_ids:
                    errors.append("Prediction IDs do not match input IDs in exact order")

    return errors


class MockTranslator:
    """Deterministic offline translator for smoke tests (never downloads weights)."""

    def __init__(self, model_id: str = "mock/offline-translator", revision: str = "mock") -> None:
        self.model_id = model_id
        self.revision = revision
        self.tokenizer_revision = revision
        self.device = "mock"
        self.precision = "mock"
        self.is_mock = True
        self.init_time_sec = 0.0
        self.target_token: str | None = None
        self.max_new_tokens = 512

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
