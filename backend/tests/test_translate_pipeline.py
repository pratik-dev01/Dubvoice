import json
import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

from transcript_loader import DEFAULT_TRANSCRIPT_PATH, load_transcript  # noqa: E402
from translate import (  # noqa: E402
    BaseTranslator,
    create_translator,
    save_translated_transcript,
    translate_transcript,
)


class DummyTranslator(BaseTranslator):
    def translate(self, text: str) -> str:
        return f"नमस्ते: {text}"


class FailingTranslator(BaseTranslator):
    def translate(self, text: str) -> str:
        raise RuntimeError("boom")


class TranslatePipelineTests(unittest.TestCase):
    def test_full_pipeline_preserves_all_segments_and_utf8(self):
        transcript = load_transcript(DEFAULT_TRANSCRIPT_PATH)
        translated = translate_transcript(transcript, DummyTranslator())

        self.assertEqual(translated["source_language"], "en")
        self.assertEqual(translated["target_language"], "hi")
        self.assertEqual(len(translated["segments"]), len(transcript["segments"]))

        first = translated["segments"][0]
        self.assertEqual(
            set(first.keys()),
            {"start", "end", "original_text", "translated_text"},
        )
        self.assertEqual(first["start"], transcript["segments"][0]["start"])
        self.assertEqual(first["end"], transcript["segments"][0]["end"])
        self.assertEqual(first["original_text"], transcript["segments"][0]["text"].strip())

        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "translated_transcript.json"
            save_translated_transcript(translated, out_path)
            raw = out_path.read_text(encoding="utf-8")
            self.assertIn("नमस्ते:", raw)
            self.assertEqual(json.loads(raw), translated)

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
