import json
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_VIDEO_PATH = BACKEND_DIR / "input.mp4"
DEFAULT_AUDIO_PATH = BACKEND_DIR / "output" / "synchronized_hindi_audio.wav"
DEFAULT_OUTPUT_PATH = BACKEND_DIR / "output" / "dubbed_video.mp4"

DEFAULT_AUDIO_BITRATE = "192k"
DURATION_WARN_THRESHOLD_SEC = 0.5


def probe_media(file_path: Path) -> dict:
    """Inspect a media file using ffprobe and return parsed format/stream info."""
    if not file_path.exists():
        raise FileNotFoundError(f"Media file not found: {file_path}")
    if not file_path.is_file():
        raise ValueError(f"Path is not a file: {file_path}")
    if file_path.stat().st_size == 0:
        raise ValueError(f"Media file is empty: {file_path}")

    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(file_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise RuntimeError(
            "ffprobe not found. Install FFmpeg to inspect and render video files."
        ) from exc

    if result.returncode != 0:
        raise RuntimeError(
            f"ffprobe failed for {file_path}: {result.stderr.strip()}"
        )

    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Could not parse ffprobe output for {file_path}: {exc}") from exc

    streams = data.get("streams", [])
    fmt = data.get("format", {})
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    return {
        "format": fmt,
        "duration": float(fmt["duration"]) if fmt.get("duration") else 0.0,
        "video_stream": video_stream,
        "audio_stream": audio_stream,
    }


def validate_inputs(video_path: Path, audio_path: Path) -> tuple[dict, dict, float]:
    """Validate both input files and compute duration difference (audio - video)."""
    video_info = probe_media(video_path)
    audio_info = probe_media(audio_path)

    if not video_info["video_stream"]:
        raise ValueError(f"No video stream found in {video_path}.")
    if not audio_info["audio_stream"]:
        raise ValueError(f"No audio stream found in {audio_path}.")

    duration_diff = audio_info["duration"] - video_info["duration"]
    return video_info, audio_info, duration_diff


def build_ffmpeg_command(
    video_path: Path,
    audio_path: Path,
    output_path: Path,
    audio_bitrate: str = DEFAULT_AUDIO_BITRATE,
) -> list[str]:
    """Build FFmpeg command that copies video losslessly and replaces audio with AAC Hindi."""
    return [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        audio_bitrate,
        "-metadata:s:a:0",
        "language=hin",
        "-movflags",
        "+faststart",
        str(output_path),
    ]


def validate_rendered_video(output_path: Path) -> dict:
    """Probe the rendered MP4 and return a concise validation summary."""
    info = probe_media(output_path)
    v = info["video_stream"]
    a = info["audio_stream"]

    if not v:
        raise RuntimeError(f"Rendered video is missing a video stream: {output_path}")
    if not a:
        raise RuntimeError(f"Rendered video is missing an audio stream: {output_path}")

    return {
        "output_path": str(output_path),
        "file_size_bytes": output_path.stat().st_size,
        "format_duration": round(info["duration"], 3),
        "video_duration": round(float(v["duration"]), 3) if v.get("duration") else None,
        "audio_duration": round(float(a["duration"]), 3) if a.get("duration") else None,
        "width": v.get("width"),
        "height": v.get("height"),
        "aspect_ratio": v.get("display_aspect_ratio"),
        "frame_rate": v.get("r_frame_rate"),
        "video_codec": v.get("codec_name"),
        "audio_codec": a.get("codec_name"),
        "audio_sample_rate": int(a["sample_rate"]) if a.get("sample_rate") else None,
        "audio_channels": a.get("channels"),
        "audio_language": a.get("tags", {}).get("language"),
    }


def render_dubbed_video(
    video_path: Path = DEFAULT_VIDEO_PATH,
    audio_path: Path = DEFAULT_AUDIO_PATH,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    audio_bitrate: str = DEFAULT_AUDIO_BITRATE,
) -> dict:
    """Combine original video with synchronized Hindi audio and validate output."""
    _, _, duration_diff = validate_inputs(video_path, audio_path)

    if abs(duration_diff) > DURATION_WARN_THRESHOLD_SEC:
        print(
            f"Warning: audio/video duration mismatch is {duration_diff:+.3f}s. "
            "Preserving full streams without truncation.",
            file=sys.stderr,
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = build_ffmpeg_command(video_path, audio_path, output_path, audio_bitrate)

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise RuntimeError(
            "ffmpeg not found. Install FFmpeg to render dubbed videos."
        ) from exc

    if result.returncode != 0:
        raise RuntimeError(
            f"FFmpeg video rendering failed:\n{result.stderr.strip()}"
        )

    summary = validate_rendered_video(output_path)
    summary["input_duration_diff_sec"] = round(duration_diff, 4)
    return summary


if __name__ == "__main__":
    try:
        summary = render_dubbed_video()
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    size_mb = summary["file_size_bytes"] / (1024 * 1024)
    print(f"Rendered dubbed video: {summary['output_path']} ({size_mb:.2f} MB)")
    print(
        f"Video: {summary['video_codec']}, "
        f"{summary['width']}x{summary['height']} ({summary['aspect_ratio']}), "
        f"{summary['frame_rate']} fps, duration={summary['video_duration']}s"
    )
    print(
        f"Audio: {summary['audio_codec']}, "
        f"{summary['audio_sample_rate']} Hz, {summary['audio_channels']} ch, "
        f"lang={summary['audio_language']}, duration={summary['audio_duration']}s"
    )
    print(
        f"Format duration: {summary['format_duration']}s "
        f"(input audio-video diff: {summary['input_duration_diff_sec']:+.4f}s)"
    )
