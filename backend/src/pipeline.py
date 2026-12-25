import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from render_video import render_dubbed_video  # noqa: E402
from sync_audio import synchronize_audio  # noqa: E402
from transcribe import (  # noqa: E402
    load_model as load_whisper_model,
    save_transcript,
    transcribe_audio,
    validate_audio_file,
)
from transcript_loader import load_transcript  # noqa: E402
from translate import (  # noqa: E402
    create_fallback_translator_if_enabled,
    create_translator,
    save_translated_transcript,
    translate_transcript,
)
from tts import DEFAULT_SAMPLE_RATE, run_tts_pipeline  # noqa: E402

ProgressCallback = Callable[[str], None]


def extract_audio(
    input_video_path: Path,
    output_audio_path: Path,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
) -> Path:
    """Extract mono PCM_16 WAV audio from a video file using FFmpeg."""
    if not input_video_path.exists():
        raise FileNotFoundError(f"Input video not found: {input_video_path}")

    output_audio_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_video_path),
        "-vn",
        "-ar",
        str(sample_rate),
        "-ac",
        "1",
        "-c:a",
        "pcm_s16le",
        str(output_audio_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise RuntimeError(
            "ffmpeg not found. Install FFmpeg to extract audio from video."
        ) from exc

    if result.returncode != 0:
        raise RuntimeError(
            f"FFmpeg audio extraction failed for {input_video_path}: "
            f"{result.stderr.strip()}"
        )

    validate_audio_file(output_audio_path)
    return output_audio_path


def process_video(
    input_path: Path,
    output_dir: Path,
    progress_callback: ProgressCallback | None = None,
) -> dict:
    """Run the existing Phases 1–6 dubbing pipeline with isolated per-job paths."""
    def report(stage: str) -> None:
        if progress_callback is not None:
            progress_callback(stage)

    output_dir = output_dir.resolve()
    input_path = input_path.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    audio_path = output_dir / "audio.wav"
    transcript_path = output_dir / "transcript.json"
    translated_path = output_dir / "translated_transcript.json"
    hindi_segments_dir = output_dir / "hindi_segments"
    hindi_audio_path = output_dir / "hindi_audio.wav"
    audio_metadata_path = output_dir / "audio_metadata.json"
    synced_audio_path = output_dir / "synchronized_hindi_audio.wav"
    sync_report_path = output_dir / "sync_report.json"
    final_video_path = output_dir / "dubbed_video.mp4"

    # Phase 1: Audio extraction
    report("extracting_audio")
    extract_audio(input_path, audio_path)

    # Phase 2: Speech-to-Text
    report("transcribing")
    whisper_model = load_whisper_model()
    transcript = transcribe_audio(audio_path, whisper_model)
    save_transcript(transcript, transcript_path)

    # Phase 3: Translation (EN -> Hinglish / HI)
    report("translating")
    loaded_transcript = load_transcript(transcript_path)
    translator = create_translator()
    fallback_translator = create_fallback_translator_if_enabled(translator)
    translated = translate_transcript(
        loaded_transcript,
        translator,
        fallback_translator=fallback_translator,
    )
    save_translated_transcript(translated, translated_path)

    # Phase 4: Hindi TTS generation
    report("generating_speech")
    tts_metadata = run_tts_pipeline(
        input_path=translated_path,
        segments_dir=hindi_segments_dir,
        combined_audio_path=hindi_audio_path,
        metadata_path=audio_metadata_path,
        base_dir=output_dir,
    )

    # Phase 5: Audio synchronization
    report("synchronizing_audio")
    sync_report = synchronize_audio(
        metadata_path=audio_metadata_path,
        video_path=input_path,
        fallback_audio_path=audio_path,
        output_audio_path=synced_audio_path,
        report_path=sync_report_path,
        base_dir=output_dir,
    )

    # Phase 6: Final video rendering & validation
    report("rendering_video")
    render_summary = render_dubbed_video(
        video_path=input_path,
        audio_path=synced_audio_path,
        output_path=final_video_path,
    )

    if not final_video_path.exists() or final_video_path.stat().st_size == 0:
        raise RuntimeError(
            f"Final dubbed video was not created or is empty: {final_video_path}"
        )

    return {
        "output_video_path": str(final_video_path),
        "audio_path": str(audio_path),
        "transcript_path": str(transcript_path),
        "translated_transcript_path": str(translated_path),
        "audio_metadata_path": str(audio_metadata_path),
        "synchronized_audio_path": str(synced_audio_path),
        "sync_report_path": str(sync_report_path),
        "tts_segments": tts_metadata.get("generated_segments"),
        "sync_duration_diff_ms": sync_report.get("duration_difference_ms"),
        "video_summary": render_summary,
    }
