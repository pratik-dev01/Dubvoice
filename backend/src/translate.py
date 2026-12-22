import json
import sys
from abc import ABC, abstractmethod
from pathlib import Path

from transcript_loader import DEFAULT_TRANSCRIPT_PATH, load_transcript

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_PATH = BACKEND_DIR / "translated_transcript.json"
DEFAULT_MODEL_NAME = "Helsinki-NLP/opus-mt-en-hi"
DEFAULT_TARGET_LANGUAGE = "hi"


class BaseTranslator(ABC):
    """Common interface so another translation provider can be plugged in later."""

    @abstractmethod
    def translate(self, text: str) -> str:
        """Translate a single text string."""


class OpusMTTranslator(BaseTranslator):
    """Local English-to-Hindi translator using Helsinki-NLP/opus-mt-en-hi."""

    def __init__(self, model_name: str = DEFAULT_MODEL_NAME) -> None:
        try:
            import torch
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        except ImportError as exc:
            raise RuntimeError(
                "Missing translation libraries. Install them with:\n"
                "  pip install torch --index-url https://download.pytorch.org/whl/cpu\n"
                "  pip install transformers sentencepiece sacremoses"
            ) from exc

        self._torch = torch
        self.model_name = model_name

        try:
            self._tokenizer = AutoTokenizer.from_pretrained(model_name)
            try:
                self._model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
            except Exception as load_exc:
                if "weights_only" not in str(load_exc):
                    raise
                # Workaround for transformers 5.27.1 bug in modeling_utils.py:4634
                # where weights_only=False is dropped for legacy .bin checkpoints.
                from huggingface_hub import hf_hub_download
                from transformers import AutoConfig

                config = AutoConfig.from_pretrained(model_name)
                ckpt_path = hf_hub_download(model_name, "pytorch_model.bin")
                state_dict = torch.load(
                    ckpt_path, map_location="cpu", weights_only=False
                )
                self._model = AutoModelForSeq2SeqLM.from_config(config)
                self._model.load_state_dict(state_dict, strict=False)
                self._model.tie_weights()
            self._model.to("cpu")
            self._model.eval()
        except Exception as exc:
            raise RuntimeError(
                f"Failed to load translation model '{model_name}': {exc}"
            ) from exc

    def translate(self, text: str) -> str:
        cleaned = text.strip()
        if not cleaned:
            return ""

        try:
            inputs = self._tokenizer(
                cleaned,
                return_tensors="pt",
                truncation=True,
                max_length=512,
            )
            with self._torch.no_grad():
                outputs = self._model.generate(**inputs, max_length=512)
            return self._tokenizer.decode(
                outputs[0], skip_special_tokens=True
            ).strip()
        except Exception as exc:
            raise RuntimeError(
                f"Translation failed for '{cleaned[:50]}': {exc}"
            ) from exc


def translate_segments(segments: list[dict], translator: BaseTranslator) -> list[dict]:
    """Translate transcript segments while preserving timestamps and original text."""
    results = []

    for index, seg in enumerate(segments):
        original_text = seg["text"].strip()
        try:
            translated_text = translator.translate(original_text)
        except Exception as exc:
            raise RuntimeError(
                f"Failed on segment {index} ({seg['start']}s -> {seg['end']}s): {exc}"
            ) from exc

        results.append(
            {
                "start": seg["start"],
                "end": seg["end"],
                "original_text": original_text,
                "translated_text": translated_text,
            }
        )

    return results


def translate_transcript(
    transcript: dict,
    translator: BaseTranslator,
    target_language: str = DEFAULT_TARGET_LANGUAGE,
) -> dict:
    """Translate an entire validated transcript dictionary."""
    return {
        "source_language": transcript["language"],
        "target_language": target_language,
        "segments": translate_segments(transcript["segments"], translator),
    }


def save_translated_transcript(data: dict, output_path: Path) -> None:
    """Save the translated transcript as UTF-8 JSON (keeps Hindi text readable)."""
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except OSError as exc:
        raise RuntimeError(
            f"Failed to write translated transcript to {output_path}: {exc}"
        ) from exc


def create_translator(provider: str = "opus-mt") -> BaseTranslator:
    if provider == "opus-mt":
        return OpusMTTranslator()
    raise ValueError(f"Unsupported translation provider: {provider}")


if __name__ == "__main__":
    try:
        transcript = load_transcript(DEFAULT_TRANSCRIPT_PATH)
        translator = create_translator("opus-mt")
        translated = translate_transcript(transcript, translator)
        save_translated_transcript(translated, DEFAULT_OUTPUT_PATH)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(
        f"Translated {len(translated['segments'])} segments "
        f"({translated['source_language']} -> {translated['target_language']})"
    )
    print(f"Saved translated transcript to: {DEFAULT_OUTPUT_PATH}")
