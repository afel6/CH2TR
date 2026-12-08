"""NLLB-200-distilled-600M and M2M100-418M translation adapters."""

from __future__ import annotations

from ch2tr.utils.logging import die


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


class NLLBTranslator:
    """Adapter for facebook/nllb-200-distilled-600M.

    Uses NLLB language codes (zho_Hans, eng_Latn, tur_Latn) — NOT FLORES+ dataset configs.
    """

    def __init__(
        self,
        model_id: str = "facebook/nllb-200-distilled-600M",
        device: str | None = None,
        max_new_tokens: int = 512,
    ) -> None:
        self.model_id = model_id
        self.revision = "verified-hf-hub"
        self.max_new_tokens = max_new_tokens
        self.device = _resolve_device(device)
        try:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer  # type: ignore
        except ImportError:
            die("Package 'transformers>=4.44,<5.0.0' is required for NLLB inference.", exit_code=2)
        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(model_id).to(self.device)
        self.model.eval()

    def translate_batch(
        self,
        texts: list[str],
        src_lang: str,
        tgt_lang: str,
        num_beams: int = 4,
    ) -> list[str]:
        import torch  # type: ignore

        self.tokenizer.src_lang = src_lang
        encoded = self.tokenizer(
            texts,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=512,
        ).to(self.device)
        forced_bos = self.tokenizer.convert_tokens_to_ids(tgt_lang)
        with torch.no_grad():
            generated = self.model.generate(
                **encoded,
                forced_bos_token_id=forced_bos,
                num_beams=num_beams,
                max_new_tokens=self.max_new_tokens,
            )
        return self.tokenizer.batch_decode(generated, skip_special_tokens=True)


class M2M100Translator:
    """Adapter for facebook/m2m100_418M (uses ISO codes: zh, en, tr)."""

    def __init__(
        self,
        model_id: str = "facebook/m2m100_418M",
        device: str | None = None,
        max_new_tokens: int = 512,
    ) -> None:
        self.model_id = model_id
        self.revision = "verified-hf-hub"
        self.max_new_tokens = max_new_tokens
        self.device = _resolve_device(device)
        try:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer  # type: ignore
        except ImportError:
            die("Package 'transformers>=4.44,<5.0.0' is required for M2M100 inference.", exit_code=2)
        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(model_id).to(self.device)
        self.model.eval()

    def translate_batch(
        self,
        texts: list[str],
        src_lang: str,
        tgt_lang: str,
        num_beams: int = 4,
    ) -> list[str]:
        import torch  # type: ignore

        self.tokenizer.src_lang = src_lang
        encoded = self.tokenizer(
            texts,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=512,
        ).to(self.device)
        forced_bos = self.tokenizer.get_lang_id(tgt_lang)
        with torch.no_grad():
            generated = self.model.generate(
                **encoded,
                forced_bos_token_id=forced_bos,
                num_beams=num_beams,
                max_new_tokens=self.max_new_tokens,
            )
        return self.tokenizer.batch_decode(generated, skip_special_tokens=True)
