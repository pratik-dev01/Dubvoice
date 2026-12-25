import json
import os
import re
import sys
from abc import ABC, abstractmethod
from pathlib import Path

import requests

from config import load_env_file
from transcript_loader import DEFAULT_TRANSCRIPT_PATH, load_transcript

load_env_file()

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_PATH = BACKEND_DIR / "translated_transcript.json"

DEFAULT_PROVIDER = "ollama"
DEFAULT_TARGET_LANGUAGE = "hi-en"

DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_OLLAMA_MODEL = "qwen2.5:3b"
DEFAULT_OLLAMA_TIMEOUT_SEC = 180

DEFAULT_GEMINI_MODEL = "gemini-2.0-flash"
DEFAULT_GEMINI_TIMEOUT_SEC = 60

DEFAULT_OPUS_MODEL_NAME = "Helsinki-NLP/opus-mt-en-hi"

DEFAULT_WINDOW_SIZE = 6
DEFAULT_CONTEXT_SIZE = 2

HINGLISH_SYSTEM_PROMPT = """You are an expert English-to-Hinglish dubbing translator for spoken YouTube videos.

Rules:
1. Understand the full meaning using the surrounding context_before and context_after segments.
2. Translate ONLY the segments inside `target_segments`. Do NOT translate context_before or context_after.
3. Produce natural, conversational spoken Hindi (in Devanagari script) mixed with everyday English words (Latin script) — the way an Indian creator naturally speaks Hinglish.
4. Keep technical terms, product names, programming terms, science terms, and commonly spoken English words in English (e.g., server, file, upload, process, code, API, neutrino, quarks, Planck Length, physics).
5. Avoid overly formal or robotic textbook Hindi (do NOT write "संसाधित करना" when "process करना" sounds natural).
6. Preserve the original meaning, humor, tone, and sentence boundaries split across segments.
7. Map output strictly 1-to-1 to each input `id` in `target_segments`. Never merge, drop, or duplicate segments.
8. Return ONLY valid JSON with this exact schema:
{"translations": [{"id": 0, "text": "..."}]}"""


def _get_env_int(name: str, default: int, min_value: int = 0) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got '{raw}'.") from exc
    if value < min_value:
        raise ValueError(f"Environment variable {name} must be >= {min_value}, got {value}.")
    return value


def _get_env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def build_window_prompt(
    segments: list[dict],
    context_before: list[str],
    context_after: list[str],
) -> str:
    payload = {
        "context_before": context_before,
        "target_segments": [
            {"id": idx, "text": seg["text"].strip()}
            for idx, seg in enumerate(segments)
        ],
        "context_after": context_after,
    }
    return (
        "Translate `target_segments` into natural conversational Hinglish "
        "using the surrounding context. Return strict JSON only.\n\n"
        f"{json.dumps(payload, indent=2, ensure_ascii=False)}"
    )


def _strip_code_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else cleaned


def parse_window_response(raw_text: str, source_segments: list[dict]) -> list[str]:
    """Parse and strictly validate LLM JSON output for a segment window."""
    if not raw_text or not raw_text.strip():
        raise RuntimeError("Translation provider returned an empty response.")

    cleaned = _strip_code_fences(raw_text)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Translation provider returned invalid JSON: {exc}. "
            f"Snippet: {cleaned[:200]!r}"
        ) from exc

    if not isinstance(data, dict) or "translations" not in data:
        raise RuntimeError(
            "Translation response JSON must be an object containing a 'translations' list."
        )

    items = data["translations"]
    if not isinstance(items, list):
        raise RuntimeError("'translations' field must be a list.")

    expected_count = len(source_segments)
    if len(items) != expected_count:
        raise RuntimeError(
            f"Segment count mismatch: expected {expected_count}, got {len(items)}."
        )

    mapped: dict[int, str] = {}
    for entry in items:
        if not isinstance(entry, dict) or "id" not in entry or "text" not in entry:
            raise RuntimeError(
                f"Malformed translation item (expected {{'id', 'text'}}): {entry!r}"
            )
        seg_id = entry["id"]
        text = entry["text"]
        if not isinstance(seg_id, int) or isinstance(seg_id, bool):
            raise RuntimeError(f"Invalid segment id type: {seg_id!r}")
        if seg_id in mapped:
            raise RuntimeError(f"Duplicate segment id in response: {seg_id}")
        if not isinstance(text, str):
            raise RuntimeError(f"Translated text for id {seg_id} must be a string.")
        mapped[seg_id] = text.strip()

    results: list[str] = []
    for expected_id, source_seg in enumerate(source_segments):
        if expected_id not in mapped:
            raise RuntimeError(f"Missing translation for segment id {expected_id}.")
        translated_text = mapped[expected_id]
        if source_seg["text"].strip() and not translated_text:
            raise RuntimeError(
                f"Empty translation returned for non-empty segment id {expected_id}."
            )
        results.append(translated_text)

    return results


class BaseTranslator(ABC):
    """Common interface for all translation providers."""

    provider_name: str = "base"

    @abstractmethod
    def translate(self, text: str) -> str:
        """Translate a single text string."""

    def translate_window(
        self,
        segments: list[dict],
        context_before: list[str] | None = None,
        context_after: list[str] | None = None,
    ) -> list[str]:
        """Translate a window of segments with optional surrounding context.

        Providers without instruction-following support default to single-segment
        translation.
        """
        del context_before, context_after
        return [self.translate(seg["text"].strip()) for seg in segments]


class OllamaHinglishTranslator(BaseTranslator):
    """Context-aware Hinglish translator powered by a local Ollama LLM."""

    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        timeout_sec: int | None = None,
    ) -> None:
        self.model = (model or os.getenv("OLLAMA_MODEL") or DEFAULT_OLLAMA_MODEL).strip()
        self.base_url = (
            base_url or os.getenv("OLLAMA_BASE_URL") or DEFAULT_OLLAMA_BASE_URL
        ).rstrip("/")
        self.timeout_sec = (
            timeout_sec
            if timeout_sec is not None
            else _get_env_int("OLLAMA_TIMEOUT_SEC", DEFAULT_OLLAMA_TIMEOUT_SEC, min_value=1)
        )
        self.provider_name = f"ollama:{self.model}"

    def _chat(self, user_prompt: str) -> str:
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.2},
            "messages": [
                {"role": "system", "content": HINGLISH_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            response = requests.post(url, json=payload, timeout=self.timeout_sec)
        except requests.Timeout as exc:
            raise RuntimeError(
                f"Ollama request timed out after {self.timeout_sec}s ({self.model})."
            ) from exc
        except requests.ConnectionError as exc:
            raise RuntimeError(
                f"Cannot connect to Ollama at {self.base_url}. "
                "Start it with 'ollama serve' and ensure the model is pulled "
                f"('ollama pull {self.model}')."
            ) from exc
        except requests.RequestException as exc:
            raise RuntimeError(f"Ollama request failed: {exc}") from exc

        if response.status_code != 200:
            raise RuntimeError(
                f"Ollama returned HTTP {response.status_code}: {response.text[:300]}"
            )

        try:
            body = response.json()
            return body["message"]["content"]
        except (ValueError, KeyError, TypeError) as exc:
            raise RuntimeError(
                f"Unexpected Ollama API response format: {exc}"
            ) from exc

    def translate_window(
        self,
        segments: list[dict],
        context_before: list[str] | None = None,
        context_after: list[str] | None = None,
    ) -> list[str]:
        if not segments:
            return []
        prompt = build_window_prompt(
            segments=segments,
            context_before=context_before or [],
            context_after=context_after or [],
        )
        raw = self._chat(prompt)
        return parse_window_response(raw, segments)

    def translate(self, text: str) -> str:
        if not text.strip():
            return ""
        return self.translate_window([{"text": text}], [], [])[0]


class GeminiHinglishTranslator(BaseTranslator):
    """Optional context-aware Hinglish translator using Gemini REST API."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_sec: int | None = None,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip()
        if not self.api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is required when DUBVOICE_TRANSLATION_PROVIDER=gemini."
            )
        self.model = (model or os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()
        self.timeout_sec = (
            timeout_sec
            if timeout_sec is not None
            else _get_env_int("GEMINI_TIMEOUT_SEC", DEFAULT_GEMINI_TIMEOUT_SEC, min_value=1)
        )
        self.provider_name = f"gemini:{self.model}"

    def _generate(self, user_prompt: str) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )
        payload = {
            "system_instruction": {"parts": [{"text": HINGLISH_SYSTEM_PROMPT}]},
            "contents": [{"parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        try:
            response = requests.post(
                url,
                params={"key": self.api_key},
                json=payload,
                timeout=self.timeout_sec,
            )
        except requests.Timeout as exc:
            raise RuntimeError(
                f"Gemini API request timed out after {self.timeout_sec}s ({self.model})."
            ) from exc
        except requests.RequestException as exc:
            raise RuntimeError(f"Gemini API request failed: {exc}") from exc

        if response.status_code != 200:
            raise RuntimeError(
                f"Gemini API returned HTTP {response.status_code}: {response.text[:300]}"
            )

        try:
            body = response.json()
            return body["candidates"][0]["content"]["parts"][0]["text"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"Unexpected Gemini API response format: {exc}") from exc

    def translate_window(
        self,
        segments: list[dict],
        context_before: list[str] | None = None,
        context_after: list[str] | None = None,
    ) -> list[str]:
        if not segments:
            return []
        prompt = build_window_prompt(
            segments=segments,
            context_before=context_before or [],
            context_after=context_after or [],
        )
        raw = self._generate(prompt)
        return parse_window_response(raw, segments)

    def translate(self, text: str) -> str:
        if not text.strip():
            return ""
        return self.translate_window([{"text": text}], [], [])[0]


class OpusMTTranslator(BaseTranslator):
    """Offline fallback translator using Helsinki-NLP/opus-mt-en-hi (no context window)."""

    def __init__(self, model_name: str = DEFAULT_OPUS_MODEL_NAME) -> None:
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
        self.provider_name = f"opus-mt:{model_name}"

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


def translate_segments(
    segments: list[dict],
    translator: BaseTranslator,
    window_size: int | None = None,
    context_size: int | None = None,
    fallback_translator: BaseTranslator | None = None,
) -> list[dict]:
    """Translate transcript segments in context windows while preserving timestamps."""
    if not segments:
        return []

    win_size = (
        window_size
        if window_size is not None
        else _get_env_int("DUBVOICE_TRANSLATION_WINDOW_SIZE", DEFAULT_WINDOW_SIZE, min_value=1)
    )
    ctx_size = (
        context_size
        if context_size is not None
        else _get_env_int("DUBVOICE_TRANSLATION_CONTEXT_SIZE", DEFAULT_CONTEXT_SIZE, min_value=0)
    )

    results: list[dict] = []
    total = len(segments)

    for start_idx in range(0, total, win_size):
        end_idx = min(start_idx + win_size, total)
        window = segments[start_idx:end_idx]

        before_start = max(0, start_idx - ctx_size)
        after_end = min(total, end_idx + ctx_size)
        context_before = [s["text"].strip() for s in segments[before_start:start_idx] if s["text"].strip()]
        context_after = [s["text"].strip() for s in segments[end_idx:after_end] if s["text"].strip()]

        used_provider = translator.provider_name
        try:
            translated_texts = translator.translate_window(
                window,
                context_before=context_before,
                context_after=context_after,
            )
            if len(translated_texts) != len(window):
                raise RuntimeError(
                    f"Provider '{translator.provider_name}' returned "
                    f"{len(translated_texts)} translations for {len(window)} segments."
                )
        except Exception as primary_exc:
            if fallback_translator is None:
                raise RuntimeError(
                    f"Failed on segments {start_idx}..{end_idx - 1} "
                    f"using '{translator.provider_name}': {primary_exc}"
                ) from primary_exc

            print(
                f"Warning: '{translator.provider_name}' failed on segments "
                f"{start_idx}..{end_idx - 1} ({primary_exc}). "
                f"Falling back to '{fallback_translator.provider_name}'.",
                file=sys.stderr,
            )
            translated_texts = fallback_translator.translate_window(window)
            used_provider = f"{fallback_translator.provider_name} (fallback)"

        for seg, translated_text in zip(window, translated_texts):
            results.append(
                {
                    "start": seg["start"],
                    "end": seg["end"],
                    "original_text": seg["text"].strip(),
                    "translated_text": translated_text.strip(),
                    "provider": used_provider,
                }
            )

    return results


def translate_transcript(
    transcript: dict,
    translator: BaseTranslator,
    target_language: str = DEFAULT_TARGET_LANGUAGE,
    fallback_translator: BaseTranslator | None = None,
) -> dict:
    """Translate an entire validated transcript dictionary and record provenance."""
    segments = translate_segments(
        transcript["segments"],
        translator,
        fallback_translator=fallback_translator,
    )
    providers_used = sorted({seg["provider"] for seg in segments})
    fallback_used = any("(fallback)" in p for p in providers_used)

    return {
        "source_language": transcript["language"],
        "target_language": target_language,
        "translation_provider": translator.provider_name,
        "providers_used": providers_used,
        "fallback_used": fallback_used,
        "segments": segments,
    }


def save_translated_transcript(data: dict, output_path: Path) -> None:
    """Save the translated transcript as UTF-8 JSON (keeps Devanagari readable)."""
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except OSError as exc:
        raise RuntimeError(
            f"Failed to write translated transcript to {output_path}: {exc}"
        ) from exc


def create_translator(provider: str | None = None) -> BaseTranslator:
    """Create a translation provider by name or DUBVOICE_TRANSLATION_PROVIDER."""
    selected = (
        provider if provider is not None else os.getenv("DUBVOICE_TRANSLATION_PROVIDER", DEFAULT_PROVIDER)
    ).strip().lower()

    if selected == "ollama":
        return OllamaHinglishTranslator()
    if selected == "gemini":
        return GeminiHinglishTranslator()
    if selected == "opus-mt":
        return OpusMTTranslator()

    raise ValueError(
        f"Unsupported translation provider '{selected}'. "
        "Choose one of: ollama, gemini, opus-mt."
    )


def create_fallback_translator_if_enabled(primary: BaseTranslator) -> BaseTranslator | None:
    """Return OpusMT fallback only when DUBVOICE_ALLOW_TRANSLATION_FALLBACK=true."""
    if not _get_env_bool("DUBVOICE_ALLOW_TRANSLATION_FALLBACK", default=False):
        return None
    if isinstance(primary, OpusMTTranslator):
        return None
    return OpusMTTranslator()


if __name__ == "__main__":
    try:
        transcript = load_transcript(DEFAULT_TRANSCRIPT_PATH)
        translator = create_translator()
        fallback = create_fallback_translator_if_enabled(translator)
        translated = translate_transcript(
            transcript,
            translator,
            fallback_translator=fallback,
        )
        save_translated_transcript(translated, DEFAULT_OUTPUT_PATH)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(
        f"Translated {len(translated['segments'])} segments "
        f"({translated['source_language']} -> {translated['target_language']})"
    )
    print(f"Providers used: {', '.join(translated['providers_used'])}")
    if translated["fallback_used"]:
        print(
            "Warning: fallback provider was used for one or more windows.",
            file=sys.stderr,
        )
    print(f"Saved translated transcript to: {DEFAULT_OUTPUT_PATH}")
