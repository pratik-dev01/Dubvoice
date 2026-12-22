import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_TRANSCRIPT_PATH = BACKEND_DIR / "transcript.json"


def load_transcript(input_path: Path) -> dict:
    """Load and validate a Phase 2 transcript JSON file."""
    if not input_path.exists():
        raise FileNotFoundError(f"Transcript file not found: {input_path}")
    if not input_path.is_file():
        raise ValueError(f"Transcript path is not a file: {input_path}")

    try:
        with input_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {input_path}: {exc}") from exc
    except OSError as exc:
        raise RuntimeError(f"Could not read {input_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError("Transcript JSON must be a dictionary/object.")
    if "language" not in data or not isinstance(data["language"], str):
        raise ValueError("Transcript JSON must contain a string 'language' field.")
    if "segments" not in data or not isinstance(data["segments"], list):
        raise ValueError("Transcript JSON must contain a list 'segments' field.")

    for index, segment in enumerate(data["segments"]):
        if not isinstance(segment, dict):
            raise ValueError(f"Segment {index} must be a dictionary/object.")
        for key in ("start", "end", "text"):
            if key not in segment:
                raise ValueError(f"Segment {index} is missing required field '{key}'.")
        if not isinstance(segment["start"], (int, float)) or not isinstance(
            segment["end"], (int, float)
        ):
            raise ValueError(f"Segment {index} timestamps must be numbers.")
        if not isinstance(segment["text"], str):
            raise ValueError(f"Segment {index} 'text' must be a string.")

    return data


if __name__ == "__main__":
    try:
        transcript = load_transcript(DEFAULT_TRANSCRIPT_PATH)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Language: {transcript['language']}")
    print(f"Total segments: {len(transcript['segments'])}")
    print("\nSample segments:")
    for seg in transcript["segments"][:3]:
        print(f"[{seg['start']:.2f}s -> {seg['end']:.2f}s] {seg['text']}")
