"""NLLB-200-distilled-600M and M2M100-418M translation adapters and shared GPU helpers."""

from __future__ import annotations

import gc
import time
from typing import Any

from ch2tr.utils.logging import die

VALID_DTYPES = ("fp32", "fp16")

# Verified Hugging Face commit SHAs confirmed on RTX 3060 (2026-12-09).
# Passing --pin-verified-revisions loads these exact snapshots rather than floating Hub HEAD.
VERIFIED_MODEL_REVISIONS: dict[str, str] = {
    "facebook/nllb-200-distilled-600M": "f8d333a098d19b4fd9a8b18f94170487ad3f821d",
    "facebook/m2m100_418M": "55c2e61bbf05dfb8d7abccdc3fae6fc8512fd636",
    "Helsinki-NLP/opus-mt-zh-en": "cf109095479db38d6df799875e34039d4938aaa6",
    "Helsinki-NLP/opus-mt-tc-big-en-tr": "e539fc16a8a1a0ea5950eb339b595bfcce990e90",
    "Helsinki-NLP/opus-mt-tc-big-tr-en": "2261c8fc7b1af59caee87f8ff0ecf3fbccfe8391",
    "Helsinki-NLP/opus-mt-en-zh": "408d9bc410a388e1d9aef112a2daba955b945255",
}


def get_verified_revision(model_id: str) -> str:
    """Return the verified 40-char HF commit SHA for a CH2TR translation model, or die."""
    rev = VERIFIED_MODEL_REVISIONS.get(model_id)
    if not rev:
        die(f"No verified revision recorded for model_id={model_id!r}", exit_code=2)
    return rev


def _verify_loaded_revision(requested: str | None, actual: str, model_id: str, role: str) -> str:
    """Ensure a pinned revision matches the actually loaded commit hash when known."""
    if requested and actual not in ("", "unknown") and actual != requested:
        die(
            f"Revision mismatch for {role} of {model_id}: requested {requested!r} but loaded {actual!r}",
            exit_code=2,
        )
    return actual if actual not in ("", "unknown") else (requested or "unknown")


def _resolve_device(device: str | None) -> str:
    try:
        import torch  # type: ignore
    except ImportError:
        die("Package 'torch' is required for real model inference. Use --mock for offline smoke.", exit_code=2)
    if device and device.startswith("cuda"):
        from ch2tr.utils.env import cuda_device_problem

        problem = cuda_device_problem(torch)
        if problem:
            die(problem, exit_code=2)  # never fall back to CPU silently when the GPU was asked for
    if device:
        return device
    return "cuda" if torch.cuda.is_available() else "cpu"


def _resolve_dtype(dtype: str, device: str) -> tuple[Any, str]:
    """Validate and map precision string ('fp32' | 'fp16') to torch.dtype."""
    import torch  # type: ignore

    normalized = dtype.lower().strip()
    if normalized not in VALID_DTYPES:
        die(f"Unsupported dtype {dtype!r}; expected one of {VALID_DTYPES}", exit_code=2)
    if normalized == "fp16":
        if not device.startswith("cuda"):
            die("dtype='fp16' is only supported on CUDA devices; use dtype='fp32' on CPU", exit_code=2)
        return torch.float16, "fp16"
    return torch.float32, "fp32"


def _extract_revision(obj: Any, fallback: str = "unknown") -> str:
    """Extract the actual Hugging Face snapshot commit SHA from a loaded model or tokenizer."""
    config = getattr(obj, "config", None)
    for candidate in (
        getattr(config, "_commit_hash", None),
        getattr(obj, "_commit_hash", None),
        getattr(obj, "init_kwargs", {}).get("_commit_hash") if isinstance(getattr(obj, "init_kwargs", None), dict) else None,
    ):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return fallback


def _extract_tokenizer_revision(tokenizer: Any, model_id: str, fallback: str = "unknown") -> str:
    """Resolve the tokenizer's actual HF snapshot commit SHA (never an invented placeholder)."""
    direct = _extract_revision(tokenizer, fallback="")
    if direct:
        return direct
    try:
        from pathlib import Path
        from huggingface_hub import try_to_load_from_cache  # type: ignore

        for fname in ("tokenizer_config.json", "sentencepiece.bpe.model", "source.spm", "vocab.json"):
            cached = try_to_load_from_cache(model_id, fname)
            if isinstance(cached, str):
                parts = Path(cached).parts
                if "snapshots" in parts:
                    idx = parts.index("snapshots")
                    if idx + 1 < len(parts) and parts[idx + 1]:
                        return parts[idx + 1]
    except Exception:
        pass
    return fallback


def _count_input_truncations(tokenizer: Any, texts: list[str], max_input_length: int) -> int:
    """Count inputs whose tokenized length exceeds max_input_length (never hide truncation)."""
    try:
        untruncated = tokenizer(
            texts,
            add_special_tokens=True,
            truncation=False,
            padding=False,
        )
        ids_list = untruncated.get("input_ids", []) if hasattr(untruncated, "get") else []
        return sum(1 for seq in ids_list if len(seq) > max_input_length)
    except Exception:
        return 0


def _count_max_new_token_hits(generated: Any, tokenizer: Any, max_new_tokens: int) -> int:
    """Count rows of a generate() output whose length is at least max_new_tokens and whose last id is not EOS.

    Every row of that length counts when the tokenizer has no eos_token_id. A row's length is the batch's padded
    length and includes the decoder start id, so in a batch whose longest row reaches the limit, a row that ended
    early counts too when its last id is padding: the count is an upper bound on the rows cut off by
    max_new_tokens, not an exact count. Returns 0 when `generated` cannot be read as rows of ids.
    """
    eos_id = getattr(tokenizer, "eos_token_id", None)
    hits = 0
    try:
        rows = generated.tolist() if hasattr(generated, "tolist") else list(generated)
        for seq in rows:
            if len(seq) >= max_new_tokens and (eos_id is None or seq[-1] != eos_id):
                hits += 1
    except Exception:
        return 0
    return hits


def release_cuda_memory() -> None:
    """Release unreferenced GPU allocations cleanly between experiments."""
    gc.collect()
    try:
        import torch  # type: ignore

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except ImportError:
        return


def _handle_cuda_oom(model_id: str, batch_size: int, device: str, exc: BaseException) -> None:
    """Clear CUDA cache and fail loudly with actionable VRAM diagnostics (never silently alter config)."""
    vram_note = ""
    try:
        import torch  # type: ignore

        if device.startswith("cuda") and torch.cuda.is_available():
            mib = 1024.0 * 1024.0
            alloc = torch.cuda.memory_allocated() / mib
            resv = torch.cuda.memory_reserved() / mib
            total = torch.cuda.get_device_properties(0).total_memory / mib
            vram_note = f" (allocated={alloc:.1f} MiB, reserved={resv:.1f} MiB, total={total:.1f} MiB)"
            torch.cuda.empty_cache()
    except ImportError:
        pass
    die(
        f"CUDA out-of-memory during inference for {model_id} at batch_size={batch_size}{vram_note}. "
        f"Retry with a smaller --batch-size (e.g. 4 or 1) or --dtype fp16. Original error: {exc}",
        exit_code=2,
    )


def _is_cuda_oom(exc: BaseException) -> bool:
    name = type(exc).__name__
    if name == "OutOfMemoryError":
        return True
    return isinstance(exc, RuntimeError) and "out of memory" in str(exc).lower()


class NLLBTranslator:
    """Adapter for facebook/nllb-200-distilled-600M.

    Uses NLLB language codes (zho_Hans, eng_Latn, tur_Latn) — NOT FLORES+ dataset configs.
    """

    def __init__(
        self,
        model_id: str = "facebook/nllb-200-distilled-600M",
        device: str | None = None,
        max_new_tokens: int = 512,
        max_input_length: int = 512,
        dtype: str = "fp32",
        revision: str | None = None,
    ) -> None:
        self.model_id = model_id
        self.max_new_tokens = max_new_tokens
        self.max_input_length = max_input_length
        self.device = _resolve_device(device)
        torch_dtype, self.precision = _resolve_dtype(dtype, self.device)
        self.is_mock = False
        self.target_token: str | None = None
        self._input_truncations = 0
        self._output_max_token_hits = 0

        try:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer  # type: ignore
        except ImportError:
            die("Package 'transformers>=4.44,<5.0.0' is required for NLLB inference.", exit_code=2)

        t0 = time.perf_counter()
        load_kwargs: dict[str, Any] = {}
        if revision:
            load_kwargs["revision"] = revision
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, **load_kwargs)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(
            model_id, dtype=torch_dtype, **load_kwargs
        ).to(self.device)
        self.model.eval()
        self.init_time_sec = time.perf_counter() - t0
        actual_model_rev = _extract_revision(self.model, fallback="unknown")
        self.revision = _verify_loaded_revision(revision, actual_model_rev, model_id, role="model")
        actual_tok_rev = _extract_tokenizer_revision(self.tokenizer, model_id, fallback=self.revision)
        self.tokenizer_revision = _verify_loaded_revision(revision, actual_tok_rev, model_id, role="tokenizer")

    def reset_run_stats(self) -> None:
        self._input_truncations = 0
        self._output_max_token_hits = 0

    def get_run_stats(self) -> dict[str, int]:
        return {
            "input_truncations": self._input_truncations,
            "output_max_token_hits": self._output_max_token_hits,
        }

    def _validate_lang_token(self, lang: str, role: str) -> int:
        if lang == "cmn_Hans":
            die(
                f"Invalid NLLB {role} language code 'cmn_Hans': that is the FLORES+ dataset config. "
                "Use NLLB model code 'zho_Hans' instead.",
                exit_code=2,
            )
        token_id = self.tokenizer.convert_tokens_to_ids(lang)
        unk_id = getattr(self.tokenizer, "unk_token_id", None)
        if token_id is None or token_id == unk_id:
            die(
                f"NLLB {role} language code {lang!r} is not in tokenizer vocabulary for {self.model_id}",
                exit_code=2,
            )
        return int(token_id)

    def translate_batch(
        self,
        texts: list[str],
        src_lang: str,
        tgt_lang: str,
        num_beams: int = 4,
    ) -> list[str]:
        import torch  # type: ignore

        if not texts:
            return []
        self._validate_lang_token(src_lang, role="source")
        forced_bos = self._validate_lang_token(tgt_lang, role="target")

        self.tokenizer.src_lang = src_lang
        self._input_truncations += _count_input_truncations(self.tokenizer, texts, self.max_input_length)
        encoded = self.tokenizer(
            texts,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=self.max_input_length,
        ).to(self.device)
        try:
            with torch.inference_mode():
                generated = self.model.generate(
                    **encoded,
                    forced_bos_token_id=forced_bos,
                    num_beams=num_beams,
                    do_sample=False,
                    max_new_tokens=self.max_new_tokens,
                )
        except Exception as exc:
            if _is_cuda_oom(exc):
                _handle_cuda_oom(self.model_id, len(texts), self.device, exc)
            raise
        self._output_max_token_hits += _count_max_new_token_hits(generated, self.tokenizer, self.max_new_tokens)
        return self.tokenizer.batch_decode(generated, skip_special_tokens=True)

    def close(self) -> None:
        self.model = None
        self.tokenizer = None
        release_cuda_memory()


class M2M100Translator:
    """Adapter for facebook/m2m100_418M (uses ISO codes: zh, en, tr)."""

    def __init__(
        self,
        model_id: str = "facebook/m2m100_418M",
        device: str | None = None,
        max_new_tokens: int = 512,
        max_input_length: int = 512,
        dtype: str = "fp32",
        revision: str | None = None,
    ) -> None:
        self.model_id = model_id
        self.max_new_tokens = max_new_tokens
        self.max_input_length = max_input_length
        self.device = _resolve_device(device)
        torch_dtype, self.precision = _resolve_dtype(dtype, self.device)
        self.is_mock = False
        self.target_token: str | None = None
        self._input_truncations = 0
        self._output_max_token_hits = 0

        try:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer  # type: ignore
        except ImportError:
            die("Package 'transformers>=4.44,<5.0.0' is required for M2M100 inference.", exit_code=2)

        t0 = time.perf_counter()
        load_kwargs: dict[str, Any] = {}
        if revision:
            load_kwargs["revision"] = revision
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, **load_kwargs)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(
            model_id, dtype=torch_dtype, **load_kwargs
        ).to(self.device)
        self.model.eval()
        self.init_time_sec = time.perf_counter() - t0
        actual_model_rev = _extract_revision(self.model, fallback="unknown")
        self.revision = _verify_loaded_revision(revision, actual_model_rev, model_id, role="model")
        actual_tok_rev = _extract_tokenizer_revision(self.tokenizer, model_id, fallback=self.revision)
        self.tokenizer_revision = _verify_loaded_revision(revision, actual_tok_rev, model_id, role="tokenizer")

    def reset_run_stats(self) -> None:
        self._input_truncations = 0
        self._output_max_token_hits = 0

    def get_run_stats(self) -> dict[str, int]:
        return {
            "input_truncations": self._input_truncations,
            "output_max_token_hits": self._output_max_token_hits,
        }

    def _validate_lang_id(self, lang: str, role: str) -> int:
        try:
            return int(self.tokenizer.get_lang_id(lang))
        except Exception:
            die(
                f"M2M100 {role} language code {lang!r} is not supported by {self.model_id} (expected ISO codes like 'zh', 'en', 'tr')",
                exit_code=2,
            )
            raise  # unreachable

    def translate_batch(
        self,
        texts: list[str],
        src_lang: str,
        tgt_lang: str,
        num_beams: int = 4,
    ) -> list[str]:
        import torch  # type: ignore

        if not texts:
            return []
        self._validate_lang_id(src_lang, role="source")
        forced_bos = self._validate_lang_id(tgt_lang, role="target")

        self.tokenizer.src_lang = src_lang
        self._input_truncations += _count_input_truncations(self.tokenizer, texts, self.max_input_length)
        encoded = self.tokenizer(
            texts,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=self.max_input_length,
        ).to(self.device)
        try:
            with torch.inference_mode():
                generated = self.model.generate(
                    **encoded,
                    forced_bos_token_id=forced_bos,
                    num_beams=num_beams,
                    do_sample=False,
                    max_new_tokens=self.max_new_tokens,
                )
        except Exception as exc:
            if _is_cuda_oom(exc):
                _handle_cuda_oom(self.model_id, len(texts), self.device, exc)
            raise
        self._output_max_token_hits += _count_max_new_token_hits(generated, self.tokenizer, self.max_new_tokens)
        return self.tokenizer.batch_decode(generated, skip_special_tokens=True)

    def close(self) -> None:
        self.model = None
        self.tokenizer = None
        release_cuda_memory()
