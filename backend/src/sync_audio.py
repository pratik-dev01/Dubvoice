import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_METADATA_PATH = BACKEND_DIR / "output" / "audio_metadata.json"
DEFAULT_VIDEO_PATH = BACKEND_DIR / "input.mp4"
DEFAULT_FALLBACK_AUDIO_PATH = BACKEND_DIR / "audio.wav"
DEFAULT_OUTPUT_AUDIO_PATH = BACKEND_DIR / "output" / "synchronized_hindi_audio.wav"
DEFAULT_REPORT_PATH = BACKEND_DIR / "output" / "sync_report.json"

SILENCE_THRESHOLD = 0.005
SILENCE_PAD_MS = 20.0


def load_audio_metadata(metadata_path: Path) -> dict:
    """Load and validate Phase 4 audio_metadata.json."""
    if not metadata_path.exists():
        raise FileNotFoundError(f"Audio metadata not found: {metadata_path}")
    if not metadata_path.is_file():
        raise ValueError(f"Path is not a file: {metadata_path}")

    try:
        with metadata_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {metadata_path}: {exc}") from exc
    except OSError as exc:
        raise RuntimeError(f"Could not read {metadata_path}: {exc}") from exc

    if not isinstance(data, dict) or "segments" not in data:
        raise ValueError("Metadata JSON must be an object with a 'segments' list.")
    if "sample_rate" not in data or not isinstance(data["sample_rate"], int):
        raise ValueError("Metadata JSON must contain an integer 'sample_rate'.")

    for index, seg in enumerate(data["segments"]):
        for key in ("index", "start", "end", "status"):
            if key not in seg:
                raise ValueError(f"Segment {index} is missing required field '{key}'.")
        start = float(seg["start"])
        end = float(seg["end"])
        if start < 0 or end < start:
            raise ValueError(
                f"Invalid timestamps in segment {index}: start={start}, end={end}."
            )

    return data


def get_target_duration(video_path: Path, fallback_audio_path: Path) -> float:
    """Read original video duration via ffprobe, falling back to audio.wav."""
    if video_path.exists():
        cmd = [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(video_path),
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if result.returncode == 0 and result.stdout.strip():
                return float(result.stdout.strip())
        except FileNotFoundError:
            pass

    if fallback_audio_path.exists():
        return float(sf.info(str(fallback_audio_path)).duration)

    raise FileNotFoundError(
        f"Neither video ({video_path}) nor fallback audio ({fallback_audio_path}) was found."
    )


def trim_silence(
    audio: np.ndarray,
    sample_rate: int,
    threshold: float = SILENCE_THRESHOLD,
    pad_ms: float = SILENCE_PAD_MS,
) -> np.ndarray:
    """Trim leading and trailing silence while keeping a small safety pad."""
    if audio.size == 0:
        return audio

    active = np.where(np.abs(audio) > threshold)[0]
    if active.size == 0:
        return audio

    pad_samples = int(sample_rate * (pad_ms / 1000.0))
    start = max(0, int(active[0]) - pad_samples)
    end = min(len(audio), int(active[-1]) + 1 + pad_samples)
    return audio[start:end]


def build_atempo_chain(speed_factor: float) -> str:
    """Build an FFmpeg atempo filter chain (each stage stays in [0.5, 2.0])."""
    if speed_factor <= 0:
        raise ValueError(f"speed_factor must be positive, got {speed_factor}.")

    stages: list[float] = []
    remaining = float(speed_factor)

    while remaining > 2.0:
        stages.append(2.0)
        remaining /= 2.0
    while remaining < 0.5:
        stages.append(0.5)
        remaining /= 0.5

    stages.append(remaining)
    return ",".join(f"atempo={stage:.6f}" for stage in stages)


def time_stretch_audio(
    audio: np.ndarray,
    sample_rate: int,
    speed_factor: float,
) -> np.ndarray:
    """Time-stretch audio using FFmpeg atempo without altering pitch."""
    if abs(speed_factor - 1.0) < 0.01:
        return audio

    filter_chain = build_atempo_chain(speed_factor)

    with (
        tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as in_tmp,
        tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as out_tmp,
    ):
        in_path = Path(in_tmp.name)
        out_path = Path(out_tmp.name)

    try:
        sf.write(str(in_path), audio, sample_rate, subtype="PCM_16")
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(in_path),
            "-filter:a",
            filter_chain,
            "-ar",
            str(sample_rate),
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(out_path),
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        except FileNotFoundError as exc:
            raise RuntimeError("FFmpeg not found. Install FFmpeg to run audio sync.") from exc

        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg atempo failed: {result.stderr.strip()}")

        stretched, sr = sf.read(str(out_path), dtype="float32")
        if sr != sample_rate:
            raise RuntimeError(f"Unexpected sample rate after stretching: {sr} Hz.")
        if stretched.ndim > 1:
            stretched = stretched.mean(axis=1)
        return stretched
    finally:
        in_path.unlink(missing_ok=True)
        out_path.unlink(missing_ok=True)


def synchronize_audio(
    metadata_path: Path = DEFAULT_METADATA_PATH,
    video_path: Path = DEFAULT_VIDEO_PATH,
    fallback_audio_path: Path = DEFAULT_FALLBACK_AUDIO_PATH,
    output_audio_path: Path = DEFAULT_OUTPUT_AUDIO_PATH,
    report_path: Path = DEFAULT_REPORT_PATH,
    base_dir: Path = BACKEND_DIR,
) -> dict:
    """Align generated Hindi segments to the original video timeline."""
    metadata = load_audio_metadata(metadata_path)
    sample_rate = metadata["sample_rate"]
    target_duration = get_target_duration(video_path, fallback_audio_path)
    total_samples = int(round(target_duration * sample_rate))

    timeline = np.zeros(total_samples, dtype=np.float32)
    segments = sorted(metadata["segments"], key=lambda s: float(s["start"]))

    report_segments: list[dict] = []
    stretched_count = 0
    natural_count = 0
    skipped_count = 0
    overlap_count = 0
    previous_end_sample = 0

    for i, seg in enumerate(segments):
        seg_start = float(seg["start"])
        seg_end = float(seg["end"])
        original_duration = round(seg_end - seg_start, 3)

        next_start = (
            float(segments[i + 1]["start"])
            if i + 1 < len(segments)
            else target_duration
        )
        # Allow using any silent pause after seg_end before the next segment starts.
        available_duration = max(0.05, next_start - seg_start)

        if seg["status"] != "generated" or not seg.get("audio_file"):
            skipped_count += 1
            report_segments.append(
                {
                    "index": seg["index"],
                    "start": seg_start,
                    "end": seg_end,
                    "original_duration": original_duration,
                    "available_duration": round(available_duration, 3),
                    "generated_duration": 0.0,
                    "trimmed_duration": 0.0,
                    "adjusted_duration": 0.0,
                    "speed_factor": 1.0,
                    "action": "skipped",
                    "placed_start": seg_start,
                    "placed_end": seg_start,
                    "overlap_detected": False,
                }
            )
            continue

        audio_path = base_dir / seg["audio_file"]
        if not audio_path.exists():
            raise FileNotFoundError(f"Generated segment audio not found: {audio_path}")

        audio_data, sr = sf.read(str(audio_path), dtype="float32")
        if sr != sample_rate:
            raise ValueError(
                f"Sample rate mismatch in {audio_path}: expected {sample_rate} Hz, got {sr} Hz."
            )
        if audio_data.ndim > 1:
            audio_data = audio_data.mean(axis=1)

        generated_duration = len(audio_data) / sample_rate
        trimmed = trim_silence(audio_data, sample_rate)
        trimmed_duration = len(trimmed) / sample_rate

        if trimmed_duration > available_duration:
            speed_factor = trimmed_duration / available_duration
            adjusted = time_stretch_audio(trimmed, sample_rate, speed_factor)
            action = "trimmed_and_stretched"
            stretched_count += 1
        else:
            speed_factor = 1.0
            adjusted = trimmed
            action = "trimmed_natural"
            natural_count += 1

        start_sample = int(round(seg_start * sample_rate))
        if start_sample < previous_end_sample:
            overlap_count += 1
            overlap_detected = True
            start_sample = previous_end_sample
        else:
            overlap_detected = False

        max_end_sample = min(total_samples, int(round(next_start * sample_rate)))
        allowed_samples = max(0, max_end_sample - start_sample)
        if len(adjusted) > allowed_samples:
            adjusted = adjusted[:allowed_samples]

        end_sample = start_sample + len(adjusted)
        timeline[start_sample:end_sample] = adjusted
        previous_end_sample = end_sample

        report_segments.append(
            {
                "index": seg["index"],
                "start": seg_start,
                "end": seg_end,
                "original_duration": original_duration,
                "available_duration": round(available_duration, 3),
                "generated_duration": round(generated_duration, 3),
                "trimmed_duration": round(trimmed_duration, 3),
                "adjusted_duration": round(len(adjusted) / sample_rate, 3),
                "speed_factor": round(speed_factor, 3),
                "action": action,
                "placed_start": round(start_sample / sample_rate, 3),
                "placed_end": round(end_sample / sample_rate, 3),
                "overlap_detected": overlap_detected,
            }
        )

    peak = float(np.max(np.abs(timeline))) if timeline.size > 0 else 0.0
    clipped = peak > 1.0
    if clipped:
        timeline = np.clip(timeline, -1.0, 1.0)

    output_audio_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_audio_path), timeline, sample_rate, subtype="PCM_16")
    out_info = sf.info(str(output_audio_path))

    max_speed = max((s["speed_factor"] for s in report_segments), default=1.0)
    avg_speed = (
        sum(s["speed_factor"] for s in report_segments if s["action"] != "skipped")
        / max(1, stretched_count + natural_count)
    )

    report = {
        "target_duration": round(target_duration, 3),
        "synchronized_duration": round(out_info.duration, 3),
        "duration_difference_ms": round((out_info.duration - target_duration) * 1000, 2),
        "sample_rate": out_info.samplerate,
        "channels": out_info.channels,
        "total_segments": len(report_segments),
        "stretched_segments": stretched_count,
        "natural_speed_segments": natural_count,
        "skipped_segments": skipped_count,
        "overlaps_detected": overlap_count,
        "peak_amplitude": round(peak, 4),
        "clipping_detected": clipped,
        "average_speed_factor": round(avg_speed, 3),
        "max_speed_factor": round(max_speed, 3),
        "synchronized_audio_path": str(output_audio_path.relative_to(base_dir))
        if output_audio_path.is_relative_to(base_dir)
        else str(output_audio_path),
        "segments": report_segments,
    }

    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    return report


if __name__ == "__main__":
    try:
        report = synchronize_audio()
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Original target duration:    {report['target_duration']:.3f}s")
    print(f"Synchronized Hindi duration: {report['synchronized_duration']:.3f}s")
    print(f"Difference:                  {report['duration_difference_ms']:.2f} ms")
    print(
        f"Segments: {report['total_segments']} total | "
        f"{report['stretched_segments']} stretched | "
        f"{report['natural_speed_segments']} natural | "
        f"{report['skipped_segments']} skipped"
    )
    print(
        f"Speed factor: avg={report['average_speed_factor']:.2f}x, "
        f"max={report['max_speed_factor']:.2f}x"
    )
    print(
        f"Overlaps: {report['overlaps_detected']} | "
        f"Peak: {report['peak_amplitude']:.4f} | "
        f"Clipping: {report['clipping_detected']}"
    )
    print(f"Saved audio:  {DEFAULT_OUTPUT_AUDIO_PATH}")
    print(f"Saved report: {DEFAULT_REPORT_PATH}")
