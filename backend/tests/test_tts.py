import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

from tts import (  # noqa: E402
    BaseTTSProvider,
    DEFAULT_INPUT_PATH,
    DEFAULT_SAMPLE_RATE,
    get_audio_info,
    load_translated_transcript,
    run_tts_pipeline,
)


class FakeToneTTSProvider(BaseTTSProvider):
    """Writes a short valid sine-wave WAV for deterministic offline testing."""

    def __init__(self, duration_sec: float = 0.25, sample_rate: int = DEFAULT_SAMPLE_RATE):
        self.voice = "fake-hi-voice"
        self.duration_sec = duration_sec
        self.sample_rate = sample_rate

    def synthesize(self, text: str, output_wav_path: Path) -> None:
        t = np.linspace(
            0, self.duration_sec, int(self.sample_rate * self.duration_sec), endpoint=False
        )
        wave = (0.1 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
        output_wav_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(output_wav_path), wave, self.sample_rate, subtype="PCM_16")


class FailingTTSProvider(BaseTTSProvider):
    def synthesize(self, text: str, output_wav_path: Path) -> None:
        raise RuntimeError("synthesis failed")


class TTSPipelineTests(unittest.TestCase):
    def test_load_real_translated_transcript(self):
        data = load_translated_transcript(DEFAULT_INPUT_PATH)
        self.assertEqual(data["target_language"], "hi")
        self.assertEqual(len(data["segments"]), 60)

    def test_run_pipeline_with_empty_segment_and_metadata(self):
        sample = {
            "source_language": "en",
            "target_language": "hi",
            "segments": [
                {
                    "start": 0.0,
                    "end": 2.0,
                    "original_text": "Hello",
                    "translated_text": "नमस्ते",
                },
                {
                    "start": 2.0,
                    "end": 3.0,
                    "original_text": "",
                    "translated_text": "   ",
                },
                {
                    "start": 3.0,
                    "end": 5.0,
                    "original_text": "Welcome",
                    "translated_text": "स्वागत है",
                },
            ],
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            input_path = base / "translated_transcript.json"
            input_path.write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")

            metadata = run_tts_pipeline(
                input_path=input_path,
                segments_dir=base / "output" / "hindi_segments",
                combined_audio_path=base / "output" / "hindi_audio.wav",
                metadata_path=base / "output" / "audio_metadata.json",
                provider=FakeToneTTSProvider(duration_sec=0.25),
                base_dir=base,
            )

            self.assertEqual(metadata["total_segments"], 3)
            self.assertEqual(metadata["generated_segments"], 2)
            self.assertEqual(metadata["skipped_segments"], 1)
            self.assertAlmostEqual(metadata["combined_audio_duration"], 0.5, places=2)
            self.assertEqual(metadata["segments"][1]["status"], "skipped_empty")
            self.assertIsNone(metadata["segments"][1]["audio_file"])

            combined_info = get_audio_info(base / "output" / "hindi_audio.wav")
            self.assertEqual(combined_info["sample_rate"], DEFAULT_SAMPLE_RATE)
            self.assertEqual(combined_info["channels"], 1)
            self.assertEqual(combined_info["subtype"], "PCM_16")

            raw_meta = (base / "output" / "audio_metadata.json").read_text(encoding="utf-8")
            self.assertIn("नमस्ते", raw_meta)
            self.assertEqual(json.loads(raw_meta), metadata)

    def test_missing_input_raises(self):
        with self.assertRaises(FileNotFoundError):
            load_translated_transcript(Path("/tmp/missing_translated.json"))

    def test_synthesis_failure_raises_runtime_error(self):
        sample = {
            "source_language": "en",
            "target_language": "hi",
            "segments": [
                {
                    "start": 0.0,
                    "end": 1.0,
                    "original_text": "Hi",
                    "translated_text": "नमस्ते",
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            input_path = base / "translated_transcript.json"
            input_path.write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(RuntimeError):
                run_tts_pipeline(
                    input_path=input_path,
                    segments_dir=base / "output" / "hindi_segments",
                    combined_audio_path=base / "output" / "hindi_audio.wav",
                    metadata_path=base / "output" / "audio_metadata.json",
                    provider=FailingTTSProvider(),
                    base_dir=base,
                )


if __name__ == "__main__":
    unittest.main()
