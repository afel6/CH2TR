"""OPUS-MT MarianMT adapter for two-hop English pivot (no direct zh<->tr OPUS-MT exists)."""

from __future__ import annotations

from typing import Any

from ch2tr.translation.nllb import _resolve_device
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
    if tokenizer.convert_tokens_to_ids(target_token) == tokenizer.unk_token_id:
        die(f"Target token {target_token} is not in the vocabulary of {model_id}", exit_code=2)


class MarianTranslator:
    """Single-hop Helsinki-NLP MarianMT adapter."""

    def __init__(
        self,
        model_id: str,
        device: str | None = None,
        max_new_tokens: int = 512,
        target_token: str | None = None,
    ) -> None:
        self.model_id = model_id
        self.revision = "verified-hf-hub"
        self.max_new_tokens = max_new_tokens
        self.target_token = target_token
        self.device = _resolve_device(device)
        try:
            from transformers import MarianMTModel, MarianTokenizer  # type: ignore
        except ImportError:
            die("Package 'transformers>=4.44,<5.0.0' + 'sentencepiece' required for OPUS-MT.", exit_code=2)
        self.tokenizer = MarianTokenizer.from_pretrained(model_id)
        if target_token:
            check_target_token(self.tokenizer, target_token, model_id)
        self.model = MarianMTModel.from_pretrained(model_id).to(self.device)
        self.model.eval()

    def translate_batch(
        self,
        texts: list[str],
        src_lang: str,
        tgt_lang: str,
        num_beams: int = 4,
    ) -> list[str]:
        import torch  # type: ignore

        encoded = self.tokenizer(
            with_target_token(texts, self.target_token),
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=512,
        ).to(self.device)
        with torch.no_grad():
            generated = self.model.generate(
                **encoded,
                num_beams=num_beams,
                max_new_tokens=self.max_new_tokens,
            )
        return self.tokenizer.batch_decode(generated, skip_special_tokens=True)
