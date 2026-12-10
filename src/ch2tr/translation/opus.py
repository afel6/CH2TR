"""OPUS-MT MarianMT adapter for two-hop English pivot (no direct zh<->tr OPUS-MT exists)."""

from __future__ import annotations

import time
from typing import Any

from ch2tr.translation.nllb import (
    _count_input_truncations,
    _count_max_new_token_hits,
    _extract_revision,
    _extract_tokenizer_revision,
    _handle_cuda_oom,
    _is_cuda_oom,
    _resolve_device,
    _resolve_dtype,
    _verify_loaded_revision,
    release_cuda_memory,
)
from ch2tr.utils.logging import die

# Verified Hugging Face OPUS-MT model IDs (no direct zh-tr or tr-zh OPUS-MT model exists)
OPUS_ZH_EN = "Helsinki-NLP/opus-mt-zh-en"
OPUS_EN_TR = "Helsinki-NLP/opus-mt-tc-big-en-tr"
OPUS_TR_EN = "Helsinki-NLP/opus-mt-tc-big-tr-en"
OPUS_EN_ZH = "Helsinki-NLP/opus-mt-en-zh"
# opus-mt-en-zh is multi-target: a sentence-initial >>id<< picks the variety (Simplified = cmn_Hans).
OPUS_EN_ZH_TGT_TOKEN = ">>cmn_Hans<<"


def with_target_token(texts: list[str], target_token: str | None) -> list[str]:
    """Prefix each text with a multi-target Marian token (e.g. '>>cmn_Hans<< ...'); unchanged when None."""
    return [f"{target_token} {t}" for t in texts] if target_token else list(texts)


def check_target_token(tokenizer: Any, target_token: str, model_id: str) -> None:
    """Fail at load if the target token is not in the model vocabulary (it would silently become <unk>)."""
    token_id = tokenizer.convert_tokens_to_ids(target_token)
    if token_id is None or token_id == tokenizer.unk_token_id:
        die(f"Target token {target_token} is not in the vocabulary of {model_id}", exit_code=2)


class MarianTranslator:
    """Single-hop Helsinki-NLP MarianMT adapter."""

    def __init__(
        self,
        model_id: str,
        device: str | None = None,
        max_new_tokens: int = 512,
        target_token: str | None = None,
        max_input_length: int = 512,
        dtype: str = "fp32",
        revision: str | None = None,
    ) -> None:
        self.model_id = model_id
        self.max_new_tokens = max_new_tokens
        self.max_input_length = max_input_length
        self.target_token = target_token
        self.device = _resolve_device(device)
        torch_dtype, self.precision = _resolve_dtype(dtype, self.device)
        self.is_mock = False
        self._input_truncations = 0
        self._output_max_token_hits = 0

        try:
            from transformers import MarianMTModel, MarianTokenizer  # type: ignore
        except ImportError:
            die("Package 'transformers>=4.44,<5.0.0' + 'sentencepiece' required for OPUS-MT.", exit_code=2)

        t0 = time.perf_counter()
        load_kwargs: dict[str, Any] = {}
        if revision:
            load_kwargs["revision"] = revision
        self.tokenizer = MarianTokenizer.from_pretrained(model_id, **load_kwargs)
        if target_token:
            check_target_token(self.tokenizer, target_token, model_id)
        self.model = MarianMTModel.from_pretrained(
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
        prepared = with_target_token(texts, self.target_token)
        self._input_truncations += _count_input_truncations(self.tokenizer, prepared, self.max_input_length)
        encoded = self.tokenizer(
            prepared,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=self.max_input_length,
        ).to(self.device)
        try:
            with torch.inference_mode():
                generated = self.model.generate(
                    **encoded,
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
