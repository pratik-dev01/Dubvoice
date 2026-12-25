import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import requests

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

from config import load_env_file  # noqa: E402
from transcript_loader import DEFAULT_TRANSCRIPT_PATH, load_transcript  # noqa: E402
from translate import (  # noqa: E402
    BaseTranslator,
    DEFAULT_OLLAMA_MODEL,
    GeminiHinglishTranslator,
    OllamaHinglishTranslator,
    create_translator,
    parse_window_response,
    save_translated_transcript,
    translate_segments,
    translate_transcript,
)


class DummyTranslator(BaseTranslator):
    provider_name = "dummy:hinglish"

    def translate(self, text: str) -> str:
        return f"नमस्ते: {text}"


class ContextRecordingTranslator(BaseTranslator):
    provider_name = "recorder:hinglish"

    def __init__(self):
        self.calls = []

    def translate(self, text: str) -> str:
        return text

    def translate_window(self, segments, context_before=None, context_after=None):
        self.calls.append(
            {
                "count": len(segments),
                "before": list(context_before or []),
                "after": list(context_after or []),
            }
        )
        return [f"HI:{s['text']}" for s in segments]


class FailingTranslator(BaseTranslator):
    provider_name = "failing:primary"

    def translate(self, text: str) -> str:
        raise RuntimeError("boom")


class TranslatePipelineTests(unittest.TestCase):
    def test_full_pipeline_preserves_all_segments_and_provenance(self):
        transcript = load_transcript(DEFAULT_TRANSCRIPT_PATH)
        translated = translate_transcript(transcript, DummyTranslator())

        self.assertEqual(translated["source_language"], "en")
        self.assertEqual(translated["target_language"], "hi-en")
        self.assertEqual(translated["translation_provider"], "dummy:hinglish")
        self.assertEqual(translated["providers_used"], ["dummy:hinglish"])
        self.assertFalse(translated["fallback_used"])
        self.assertEqual(len(translated["segments"]), len(transcript["segments"]))

        first = translated["segments"][0]
        self.assertEqual(
            set(first.keys()),
            {"start", "end", "original_text", "translated_text", "provider"},
        )
        self.assertEqual(first["provider"], "dummy:hinglish")
        self.assertEqual(first["start"], transcript["segments"][0]["start"])
        self.assertEqual(first["end"], transcript["segments"][0]["end"])
        self.assertEqual(first["original_text"], transcript["segments"][0]["text"].strip())

        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "translated_transcript.json"
            save_translated_transcript(translated, out_path)
            raw = out_path.read_text(encoding="utf-8")
            self.assertIn("नमस्ते:", raw)
            self.assertEqual(json.loads(raw), translated)

    def test_context_windows_include_surrounding_segments(self):
        segments = [{"start": float(i), "end": float(i + 1), "text": f"seg-{i}"} for i in range(5)]
        recorder = ContextRecordingTranslator()
        results = translate_segments(segments, recorder, window_size=2, context_size=1)

        self.assertEqual(len(results), 5)
        self.assertEqual(len(recorder.calls), 3)
        self.assertEqual(recorder.calls[0], {"count": 2, "before": [], "after": ["seg-2"]})
        self.assertEqual(recorder.calls[1], {"count": 2, "before": ["seg-1"], "after": ["seg-4"]})
        self.assertEqual(recorder.calls[2], {"count": 1, "before": ["seg-3"], "after": []})

    def test_parse_window_response_handles_code_fences_and_rejects_bad_json(self):
        segs = [{"text": "Hello"}, {"text": "World"}]
        raw_fenced = '```json\n{"translations": [{"id": 0, "text": "नमस्ते"}, {"id": 1, "text": "दुनिया"}]}\n```'
        self.assertEqual(parse_window_response(raw_fenced, segs), ["नमस्ते", "दुनिया"])

        # Invalid JSON
        with self.assertRaises(RuntimeError):
            parse_window_response("{not json", segs)

        # Wrong count
        with self.assertRaises(RuntimeError):
            parse_window_response('{"translations": [{"id": 0, "text": "Only one"}]}', segs)

        # Duplicate ID
        with self.assertRaises(RuntimeError):
            parse_window_response(
                '{"translations": [{"id": 0, "text": "A"}, {"id": 0, "text": "B"}]}',
                segs,
            )

        # Empty translation for non-empty source
        with self.assertRaises(RuntimeError):
            parse_window_response(
                '{"translations": [{"id": 0, "text": "A"}, {"id": 1, "text": "   "}]}',
                segs,
            )

    def test_fallback_is_explicitly_recorded_not_silent(self):
        sample = {
            "language": "en",
            "segments": [{"start": 0.0, "end": 1.0, "text": "Hello"}],
        }
        translated = translate_transcript(
            sample,
            FailingTranslator(),
            fallback_translator=DummyTranslator(),
        )
        self.assertTrue(translated["fallback_used"])
        self.assertEqual(translated["translation_provider"], "failing:primary")
        self.assertEqual(translated["providers_used"], ["dummy:hinglish (fallback)"])
        self.assertEqual(translated["segments"][0]["provider"], "dummy:hinglish (fallback)")

    def test_ollama_model_configuration_and_default(self):
        self.assertEqual(DEFAULT_OLLAMA_MODEL, "qwen2.5:3b")

        with patch.dict("os.environ", {}, clear=False):
            import os

            os.environ.pop("OLLAMA_MODEL", None)
            default_translator = OllamaHinglishTranslator()
            self.assertEqual(default_translator.model, "qwen2.5:3b")
            self.assertEqual(default_translator.provider_name, "ollama:qwen2.5:3b")

        with patch.dict("os.environ", {"OLLAMA_MODEL": "qwen2.5:3b"}, clear=False):
            env_translator = create_translator("ollama")
            self.assertEqual(env_translator.model, "qwen2.5:3b")

        with patch.dict("os.environ", {"OLLAMA_MODEL": "custom-model:latest"}, clear=False):
            custom_env = OllamaHinglishTranslator()
            self.assertEqual(custom_env.model, "custom-model:latest")

            explicit = OllamaHinglishTranslator(model="explicit-model:1b")
            self.assertEqual(explicit.model, "explicit-model:1b")

    def test_ollama_request_uses_configured_model(self):
        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = {
            "message": {
                "content": '{"translations": [{"id": 0, "text": "File upload कर दो।"}]}'
            }
        }
        translator = OllamaHinglishTranslator(model="qwen2.5:3b", timeout_sec=5)
        with patch("translate.requests.post", return_value=mock_resp) as mock_post:
            result = translator.translate("Upload the file.")
        self.assertEqual(result, "File upload कर दो।")
        sent_payload = mock_post.call_args.kwargs["json"]
        self.assertEqual(sent_payload["model"], "qwen2.5:3b")

    def test_load_env_file_does_not_override_existing_env(self):
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as f:
            f.write("OLLAMA_MODEL=qwen2.5:3b\n")
            f.write("DUBVOICE_TEST_ENV_VAR='from-dotenv'\n")
            env_path = Path(f.name)
        try:
            with patch.dict("os.environ", {"OLLAMA_MODEL": "override:model"}, clear=False):
                import os

                os.environ.pop("DUBVOICE_TEST_ENV_VAR", None)
                load_env_file(env_path)
                self.assertEqual(os.environ["OLLAMA_MODEL"], "override:model")
                self.assertEqual(os.environ["DUBVOICE_TEST_ENV_VAR"], "from-dotenv")
                os.environ.pop("DUBVOICE_TEST_ENV_VAR", None)
        finally:
            env_path.unlink(missing_ok=True)

    def test_ollama_connection_error_and_timeout_raise_clearly(self):
        translator = OllamaHinglishTranslator(model="qwen2.5:3b", timeout_sec=5)
        with patch("translate.requests.post", side_effect=requests.ConnectionError("refused")):
            with self.assertRaises(RuntimeError) as ctx:
                translator.translate("Hello")
            self.assertIn("ollama serve", str(ctx.exception))

        with patch("translate.requests.post", side_effect=requests.Timeout("timed out")):
            with self.assertRaises(RuntimeError) as ctx:
                translator.translate("Hello")
            self.assertIn("timed out", str(ctx.exception))

    def test_gemini_requires_api_key_and_parses_response(self):
        with patch.dict("os.environ", {"GEMINI_API_KEY": ""}, clear=False):
            with self.assertRaises(RuntimeError):
                GeminiHinglishTranslator()

        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": '{"translations": [{"id": 0, "text": "File upload कर दो।"}]}'
                            }
                        ]
                    }
                }
            ]
        }
        translator = GeminiHinglishTranslator(api_key="test-key")
        with patch("translate.requests.post", return_value=mock_resp):
            self.assertEqual(translator.translate("Upload the file."), "File upload कर दो।")

    def test_load_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            load_transcript(Path("/tmp/nonexistent_transcript.json"))

    def test_load_invalid_json_raises(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            f.write("{bad json")
            tmp_path = Path(f.name)
        try:
            with self.assertRaises(ValueError):
                load_transcript(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_translation_failure_raises_runtime_error(self):
        sample = {
            "language": "en",
            "segments": [{"start": 0.0, "end": 1.0, "text": "Hello"}],
        }
        with self.assertRaises(RuntimeError):
            translate_transcript(sample, FailingTranslator())

    def test_unknown_provider_raises(self):
        with self.assertRaises(ValueError):
            create_translator("unknown")


if __name__ == "__main__":
    unittest.main()
