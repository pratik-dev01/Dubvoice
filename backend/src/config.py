import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

INPUT_DIR = Path(
    os.getenv("DUBVOICE_INPUT_DIR", str(BACKEND_DIR / "input"))
).expanduser().resolve()

OUTPUT_DIR = Path(
    os.getenv("DUBVOICE_OUTPUT_DIR", str(BACKEND_DIR / "output"))
).expanduser().resolve()

JOBS_DIR = Path(
    os.getenv("DUBVOICE_JOBS_DIR", str(OUTPUT_DIR / "jobs"))
).expanduser().resolve()

ALLOWED_EXTENSIONS = {".mp4", ".mov", ".mkv"}
ALLOWED_CONTENT_TYPES = {
    "video/mp4",
    "video/quicktime",
    "video/x-matroska",
    "video/matroska",
    "application/octet-stream",
}

UPLOAD_CHUNK_SIZE = 1024 * 1024  # 1 MB chunks
MAX_UPLOAD_SIZE_BYTES = int(os.getenv("DUBVOICE_MAX_UPLOAD_MB", "500")) * 1024 * 1024


def ensure_directories() -> None:
    """Create required upload and job output directories if missing."""
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
