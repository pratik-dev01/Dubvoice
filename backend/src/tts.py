import asyncio
import json
import subprocess
import sys
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np
import soundfile as sf

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_INPUT_PATH = BACKEND_DIR / "translated_transcript.json"
DEFAULT_OUTPUT_DIR = BACKEND_DIR / "output"
DEFAULT_SEGMENTS_DIR = DEFAULT_OUTPUT_DIR / "hindi_segments"
DEFAULT_COMBINED_AUDIO_PATH = DEFAULT_OUTPUT_DIR / "hindi_audio.wav"
DEFAULT_METADATA_PATH = DEFAULT_OUTPUT_DIR / "audio_metadata.json"

# Natural-sounding Hindi neural voices available in edge-tts:
#   - hi-IN-MadhurNeural (male)
#   - hi-IN-SwaraNeural  (female)
DEFAULT_VOICE = "hi-IN-MadhurNeural"
DEFAULT_SAMPLE_RATE = 16000


class BaseTTSProvider(ABC):
    """Common interface so another TTS backend can be plugged in later."""

    @abstractmethod
    def synthesize(self, text: str, output_wav_path: Path) -> None:
        """Generate speech for text and write a WAV file to output_wav_path."""


class EdgeTTSProvider(BaseTTSProvider):
    """Hindi neural TTS using edge-tts + FFmpeg WAV conversion."""

    def __init__(
        self,
        voice: str = DEFAULT_VOICE,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
    ) -> None:
        try:
            import edge_tts  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                "Missing dependency 'edge-tts'. Install it with: pip install edge-tts"
            ) from exc

        self.voice = voice
        self.sample_rate = sample_rate

    async def _save_mp3(self, text: str, mp3_path: Path) -> None:
        import edge_tts

        communicate = edge_tts.Communicate(text=text, voice=self.voice)
        await communicate.save(str(mp3_path))

    def _convert_mp3_to_wav(self, mp3_path: Path, wav_path: Path) -> None:
        wav_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(mp3_path),
            "-ar",
            str(self.sample_rate),
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(wav_path),
        ]
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError as exc:
            raise RuntimeError(
                "FFmpeg not found. Install FFmpeg to convert TTS output to WAV."
            ) from exc

        if result.returncode != 0:
            raise RuntimeError(
                f"FFmpeg conversion failed for {mp3_path}: {result.stderr.strip()}"
            )

    def synthesize(self, text: str, output_wav_path: Path) -> None:
        cleaned = text.strip()
        if not cleaned:
            raise ValueError("Cannot synthesize empty text.")

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            tmp_mp3_path = Path(tmp.name)

        try:
            asyncio.run(self._save_mp3(cleaned, tmp_mp3_path))
            if not tmp_mp3_path.exists() or tmp_mp3_path.stat().st_size == 0:
                raise RuntimeError("edge-tts produced an empty audio file.")
            self._convert_mp3_to_wav(tmp_mp3_path, output_wav_path)
        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError(
                f"TTS synthesis failed for '{cleaned[:40]}': {exc}"
            ) from exc
        finally:
            tmp_mp3_path.unlink(missing_ok=True)


def load_translated_transcript(input_path: Path) -> dict:
    """Load and validate Phase 3 translated_transcript.json."""
    if not input_path.exists():
        raise FileNotFoundError(f"Translated transcript not found: {input_path}")
    if not input_path.is_file():
        raise ValueError(f"Path is not a file: {input_path}")

    try:
        with input_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {input_path}: {exc}") from exc
    except OSError as exc:
        raise RuntimeError(f"Could not read {input_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError("Translated transcript JSON must be an object.")
    if "segments" not in data or not isinstance(data["segments"], list):
        raise ValueError("Translated transcript JSON must contain a 'segments' list.")

    for index, seg in enumerate(data["segments"]):
        if not isinstance(seg, dict):
            raise ValueError(f"Segment {index} must be an object.")
        for key in ("start", "end", "original_text", "translated_text"):
            if key not in seg:
                raise ValueError(f"Segment {index} is missing required field '{key}'.")
        if not isinstance(seg["translated_text"], str):
            raise ValueError(f"Segment {index} 'translated_text' must be a string.")

    return data


def get_audio_info(wav_path: Path) -> dict:
    """Read and validate basic WAV properties using SoundFile."""
    if not wav_path.exists() or wav_path.stat().st_size == 0:
        raise ValueError(f"Audio file is missing or empty: {wav_path}")

    try:
        info = sf.info(str(wav_path))
    except sf.LibsndfileError as exc:
        raise ValueError(f"Invalid or unreadable WAV file {wav_path}: {exc}") from exc

    return {
        "sample_rate": info.samplerate,
        "channels": info.channels,
        "duration": round(info.duration, 3),
        "format": info.format,
        "subtype": info.subtype,
    }


def _relative_or_str(path: Path, base_dir: Path) -> str:
    try:
        return str(path.relative_to(base_dir))
    except ValueError:
        return str(path)


def generate_hindi_segments(
    transcript: dict,
    provider: BaseTTSProvider,
    segments_dir: Path = DEFAULT_SEGMENTS_DIR,
    base_dir: Path = BACKEND_DIR,
) -> tuple[list[Path], list[dict]]:
    """Generate one WAV file per translated segment and return paths + metadata."""
    segments_dir.mkdir(parents=True, exist_ok=True)

    generated_paths: list[Path] = []
    segment_metadata: list[dict] = []

    for index, seg in enumerate(transcript["segments"]):
        hindi_text = seg["translated_text"].strip()
        original_duration = round(float(seg["end"]) - float(seg["start"]), 3)

        if not hindi_text:
            segment_metadata.append(
                {
                    "index": index,
                    "start": seg["start"],
                    "end": seg["end"],
                    "original_duration": original_duration,
                    "original_text": seg["original_text"],
                    "translated_text": hindi_text,
                    "audio_file": None,
                    "duration": 0.0,
                    "status": "skipped_empty",
                }
            )
            continue

        segment_path = segments_dir / f"segment_{index:03d}.wav"
        try:
            provider.synthesize(hindi_text, segment_path)
        except Exception as exc:
            raise RuntimeError(
                f"Failed to generate audio for segment {index}: {exc}"
            ) from exc

        info = get_audio_info(segment_path)
        generated_paths.append(segment_path)
        segment_metadata.append(
            {
                "index": index,
                "start": seg["start"],
                "end": seg["end"],
                "original_duration": original_duration,
                "original_text": seg["original_text"],
                "translated_text": hindi_text,
                "audio_file": _relative_or_str(segment_path, base_dir),
                "duration": info["duration"],
                "status": "generated",
            }
        )

    return generated_paths, segment_metadata


def combine_audio_segments(
    segment_paths: list[Path],
    output_path: Path,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
) -> dict:
    """Concatenate segment WAV files in order into a single mono PCM_16 WAV."""
    if not segment_paths:
        raise ValueError("No generated audio segments to combine.")

    chunks: list[np.ndarray] = []
    for path in segment_paths:
        audio_data, sr = sf.read(str(path), dtype="float32")
        if sr != sample_rate:
            raise ValueError(
                f"Sample rate mismatch in {path}: expected {sample_rate} Hz, got {sr} Hz."
            )
        if audio_data.ndim > 1:
            audio_data = audio_data.mean(axis=1)
        chunks.append(audio_data)

    combined = np.concatenate(chunks)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_path), combined, sample_rate, subtype="PCM_16")
    return get_audio_info(output_path)


def save_audio_metadata(metadata: dict, output_path: Path) -> None:
    """Save segment-to-audio metadata as UTF-8 JSON."""
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
    except OSError as exc:
        raise RuntimeError(f"Failed to write metadata to {output_path}: {exc}") from exc


def run_tts_pipeline(
    input_path: Path = DEFAULT_INPUT_PATH,
    segments_dir: Path = DEFAULT_SEGMENTS_DIR,
    combined_audio_path: Path = DEFAULT_COMBINED_AUDIO_PATH,
    metadata_path: Path = DEFAULT_METADATA_PATH,
    provider: BaseTTSProvider | None = None,
    voice: str = DEFAULT_VOICE,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    base_dir: Path = BACKEND_DIR,
) -> dict:
    """Run the complete Phase 4 pipeline end-to-end."""
    transcript = load_translated_transcript(input_path)
    tts_provider = provider or EdgeTTSProvider(voice=voice, sample_rate=sample_rate)

    segment_paths, segment_metadata = generate_hindi_segments(
        transcript=transcript,
        provider=tts_provider,
        segments_dir=segments_dir,
        base_dir=base_dir,
    )
    combined_info = combine_audio_segments(
        segment_paths=segment_paths,
        output_path=combined_audio_path,
        sample_rate=sample_rate,
    )

    generated_count = len(segment_paths)
    skipped_count = len(segment_metadata) - generated_count

    metadata = {
        "source_language": transcript.get("source_language", "en"),
        "target_language": transcript.get("target_language", "hi"),
        "voice": getattr(tts_provider, "voice", voice),
        "sample_rate": combined_info["sample_rate"],
        "channels": combined_info["channels"],
        "total_segments": len(segment_metadata),
        "generated_segments": generated_count,
        "skipped_segments": skipped_count,
        "combined_audio_path": _relative_or_str(combined_audio_path, base_dir),
        "combined_audio_duration": combined_info["duration"],
        "segments": segment_metadata,
    }
    save_audio_metadata(metadata, metadata_path)
    return metadata


if __name__ == "__main__":
    try:
        metadata = run_tts_pipeline()
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(
        f"Generated {metadata['generated_segments']}/{metadata['total_segments']} "
        f"Hindi segments (skipped: {metadata['skipped_segments']})"
    )
    print(f"Voice: {metadata['voice']}")
    print(
        f"Combined audio: {DEFAULT_COMBINED_AUDIO_PATH} "
        f"({metadata['combined_audio_duration']:.2f}s, "
        f"{metadata['sample_rate']} Hz, {metadata['channels']} ch)"
    )
    print(f"Metadata saved to: {DEFAULT_METADATA_PATH}")
