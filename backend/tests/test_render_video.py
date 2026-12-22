import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

from render_video import (  # noqa: E402
    build_ffmpeg_command,
    probe_media,
    render_dubbed_video,
)


class RenderVideoTests(unittest.TestCase):
    def test_build_ffmpeg_command_copies_video_and_encodes_aac(self):
        cmd = build_ffmpeg_command(
            Path("in.mp4"), Path("hi.wav"), Path("out.mp4"), audio_bitrate="192k"
        )
        self.assertIn("copy", cmd)
        self.assertIn("aac", cmd)
        self.assertIn("0:v:0", cmd)
        self.assertIn("1:a:0", cmd)
        self.assertNotIn("-shortest", cmd)

    def test_missing_video_raises(self):
        with self.assertRaises(FileNotFoundError):
            probe_media(Path("/tmp/nonexistent_video_file.mp4"))

    def test_render_tiny_synthetic_video(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            video = base / "video.mp4"
            audio = base / "hindi.wav"
            out = base / "dubbed_video.mp4"

            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=black:s=160x120:r=15:d=1",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=440:duration=1",
                    "-c:v",
                    "libx264",
                    "-c:a",
                    "aac",
                    str(video),
                ],
                capture_output=True,
                check=True,
            )
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=660:duration=1",
                    "-ar",
                    "16000",
                    "-ac",
                    "1",
                    str(audio),
                ],
                capture_output=True,
                check=True,
            )

            summary = render_dubbed_video(video, audio, out)
            self.assertEqual(summary["video_codec"], "h264")
            self.assertEqual(summary["audio_codec"], "aac")
            self.assertEqual(summary["audio_language"], "hin")
            self.assertEqual(summary["width"], 160)
            self.assertEqual(summary["height"], 120)
            self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()
