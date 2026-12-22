from pathlib import Path

from fastapi import FastAPI

BACKEND_DIR = Path(__file__).resolve().parent.parent
UPLOADS_DIR = BACKEND_DIR / "uploads"
OUTPUT_DIR = BACKEND_DIR / "output"

app = FastAPI(
    title="DubVoice API",
    description="REST API for the DubVoice English-to-Hindi video dubbing pipeline.",
    version="0.1.0",
)


@app.get("/health")
def health_check() -> dict:
    """Confirm that the DubVoice FastAPI backend is running."""
    return {
        "status": "ok",
        "service": "dubvoice-api",
    }
