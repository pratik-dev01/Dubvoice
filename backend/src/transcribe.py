import json
import sys
from pathlib import Path

import soundfile as sf
from faster_whisper import WhisperModel

MODEL_SIZE = "base"
DEVICE = "cpu"
COMPUTE_TYPE = "int8"

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_AUDIO_PATH = BACKEND_DIR / "audio.wav"
DEFAULT_OUTPUT_PATH = BACKEND_DIR / "transcript.json"


def validate_audio_file(audio_path: Path) -> None:
    if not audio_path.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")
    if not audio_path.is_file():
        raise ValueError(f"Path is not a file: {audio_path}")
    if audio_path.stat().st_size == 0:
        raise ValueError(f"Audio file is empty: {audio_path}")

    try:
        sf.info(str(audio_path))
    except sf.LibsndfileError as exc:
        raise ValueError(f"Invalid or corrupted audio file: {audio_path}") from exc


def load_model(
    model_size: str = MODEL_SIZE,
    device: str = DEVICE,
    compute_type: str = COMPUTE_TYPE,
) -> WhisperModel:
    return WhisperModel(model_size, device=device, compute_type=compute_type)


def transcribe_audio(audio_path: Path, model: WhisperModel) -> dict:
    validate_audio_file(audio_path)

    try:
        segments_iter, info = model.transcribe(str(audio_path))
        segments = [
            {
                "start": round(segment.start, 2),
                "end": round(segment.end, 2),
                "text": segment.text.strip(),
            }
            for segment in segments_iter
        ]
    except Exception as exc:
        raise RuntimeError(f"Transcription failed for {audio_path}: {exc}") from exc

    return {
        "language": info.language,
        "segments": segments,
    }


def save_transcript(transcript: dict, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(transcript, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    try:
        validate_audio_file(DEFAULT_AUDIO_PATH)
        model = load_model()
        result = transcribe_audio(DEFAULT_AUDIO_PATH, model)
        save_transcript(result, DEFAULT_OUTPUT_PATH)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Detected language: {result['language']}")
    print(f"Total segments: {len(result['segments'])}")
    print(f"Saved transcript to: {DEFAULT_OUTPUT_PATH}")