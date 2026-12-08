"""OPUS-MT MarianMT adapter for two-hop English pivot (no direct zh<->tr OPUS-MT exists)."""

from __future__ import annotations

from ch2tr.translation.nllb import _resolve_device
from ch2tr.utils.logging import die

# Verified Hugging Face OPUS-MT model IDs (no direct zh-tr or tr-zh OPUS-MT model exists)
OPUS_ZH_EN = "Helsinki-NLP/opus-mt-zh-en"
OPUS_EN_TR = "Helsinki-NLP/opus-mt-tc-big-en-tr"
OPUS_TR_EN = "Helsinki-NLP/opus-mt-tc-big-tr-en"
OPUS_EN_ZH = "Helsinki-NLP/opus-mt-en-zh"


class MarianTranslator:
    """Single-hop Helsinki-NLP MarianMT adapter."""

    def __init__(
        self,
        model_id: str,
        device: str | None = None,
        max_new_tokens: int = 512,
    ) -> None:
        self.model_id = model_id
        self.revision = "verified-hf-hub"
        self.max_new_tokens = max_new_tokens
        self.device = _resolve_device(device)
        try:
            from transformers import MarianMTModel, MarianTokenizer  # type: ignore
        except ImportError:
            die("Package 'transformers>=4.44,<5.0.0' + 'sentencepiece' required for OPUS-MT.", exit_code=2)
        self.tokenizer = MarianTokenizer.from_pretrained(model_id)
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
            texts,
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
