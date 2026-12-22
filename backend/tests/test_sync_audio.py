import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

from sync_audio import (  # noqa: E402
    build_atempo_chain,
    load_audio_metadata,
    synchronize_audio,
    trim_silence,
)


class SyncAudioTests(unittest.TestCase):
    def test_build_atempo_chain_stays_within_bounds(self):
        self.assertEqual(build_atempo_chain(1.5), "atempo=1.500000")
        chain = build_atempo_chain(3.2)
        self.assertEqual(chain, "atempo=2.000000,atempo=1.600000")
        slow = build_atempo_chain(0.25)
        self.assertEqual(slow, "atempo=0.500000,atempo=0.500000")

    def test_trim_silence_removes_dead_edges(self):
        sr = 16000
        silence = np.zeros(sr // 2, dtype=np.float32)
        tone = 0.2 * np.ones(sr // 2, dtype=np.float32)
        audio = np.concatenate([silence, tone, silence])
        trimmed = trim_silence(audio, sr, threshold=0.005, pad_ms=20.0)
        self.assertLess(len(trimmed), len(audio))
        self.assertGreaterEqual(len(trimmed), len(tone))

    def test_synchronize_places_segments_without_overlap(self):
        sr = 16000
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            seg_dir = base / "output" / "hindi_segments"
            seg_dir.mkdir(parents=True)

            # Segment 0: 0.5s tone at start=0.0..1.0
            t0 = np.linspace(0, 0.5, int(sr * 0.5), endpoint=False)
            sf.write(str(seg_dir / "segment_000.wav"), 0.1 * np.sin(2 * np.pi * 440 * t0), sr, subtype="PCM_16")
            # Segment 1: 2.0s tone squeezed into available 1.0s (start=1.5..2.5)
            t1 = np.linspace(0, 2.0, int(sr * 2.0), endpoint=False)
            sf.write(str(seg_dir / "segment_001.wav"), 0.1 * np.sin(2 * np.pi * 440 * t1), sr, subtype="PCM_16")

            fallback_audio = base / "audio.wav"
            sf.write(str(fallback_audio), np.zeros(sr * 3, dtype=np.float32), sr, subtype="PCM_16")

            metadata = {
                "sample_rate": sr,
                "segments": [
                    {"index": 0, "start": 0.0, "end": 1.0, "status": "generated", "audio_file": "output/hindi_segments/segment_000.wav"},
                    {"index": 1, "start": 1.5, "end": 2.5, "status": "generated", "audio_file": "output/hindi_segments/segment_001.wav"},
                ],
            }
            meta_path = base / "output" / "audio_metadata.json"
            meta_path.write_text(json.dumps(metadata), encoding="utf-8")

            report = synchronize_audio(
                metadata_path=meta_path,
                video_path=base / "missing.mp4",
                fallback_audio_path=fallback_audio,
                output_audio_path=base / "output" / "synchronized_hindi_audio.wav",
                report_path=base / "output" / "sync_report.json",
                base_dir=base,
            )

            self.assertAlmostEqual(report["synchronized_duration"], 3.0, places=2)
            self.assertEqual(report["overlaps_detected"], 0)
            self.assertFalse(report["clipping_detected"])
            self.assertEqual(report["natural_speed_segments"], 1)
            self.assertEqual(report["stretched_segments"], 1)

    def test_invalid_timestamps_rejected(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(
                {
                    "sample_rate": 16000,
                    "segments": [{"index": 0, "start": 5.0, "end": 2.0, "status": "generated"}],
                },
                f,
            )
            tmp_path = Path(f.name)
        try:
            with self.assertRaises(ValueError):
                load_audio_metadata(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
