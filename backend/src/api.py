import sys
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import config  # noqa: E402
from database import init_db  # noqa: E402
from job_manager import JobManager  # noqa: E402
from pipeline import process_video  # noqa: E402

# Keep backwards-compatible constants from Task 1.
BACKEND_DIR = config.BACKEND_DIR
UPLOADS_DIR = config.INPUT_DIR
OUTPUT_DIR = config.OUTPUT_DIR


@asynccontextmanager
async def lifespan(_app: FastAPI):
    config.ensure_directories()
    init_db()
    yield


app = FastAPI(
    title="DubVoice API",
    description="REST API for the DubVoice English-to-Hindi video dubbing pipeline.",
    version="0.3.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

job_manager = JobManager()


def _sanitize_filename(raw_name: str | None) -> str:
    """Strip directory components to prevent path traversal attacks."""
    if not raw_name:
        return ""
    return Path(raw_name.replace("\\", "/")).name.strip()


def _validate_upload_metadata(filename: str, content_type: str | None) -> str:
    """Validate extension and content type; return lowercase extension."""
    if not filename:
        raise HTTPException(status_code=400, detail="Uploaded file must have a filename.")

    ext = Path(filename).suffix.lower()
    if ext not in config.ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(config.ALLOWED_EXTENSIONS))
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext or 'none'}'. Allowed formats: {allowed}.",
        )

    if content_type:
        base_content_type = content_type.split(";", 1)[0].strip().lower()
        if base_content_type not in config.ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported content type '{content_type}'.",
            )

    return ext


@app.get("/health")
def health_check() -> dict:
    """Confirm that the DubVoice FastAPI backend is running."""
    return {
        "status": "ok",
        "service": "dubvoice-api",
    }


@app.post("/upload")
async def upload_video(file: UploadFile = File(...)) -> dict:
    """Upload a video file using chunked streaming writes."""
    safe_name = _sanitize_filename(file.filename)
    ext = _validate_upload_metadata(safe_name, file.content_type)

    config.ensure_directories()
    file_id = str(uuid.uuid4())
    destination = (config.INPUT_DIR / f"{file_id}{ext}").resolve()

    if destination.parent != config.INPUT_DIR.resolve():
        raise HTTPException(status_code=400, detail="Invalid upload destination path.")

    total_bytes = 0
    try:
        with destination.open("wb") as out_file:
            while True:
                chunk = await file.read(config.UPLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > config.MAX_UPLOAD_SIZE_BYTES:
                    max_mb = config.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)
                    raise HTTPException(
                        status_code=413,
                        detail=f"Uploaded file exceeds maximum allowed size of {max_mb} MB.",
                    )
                out_file.write(chunk)
    except HTTPException:
        destination.unlink(missing_ok=True)
        raise
    except OSError as exc:
        destination.unlink(missing_ok=True)
        raise HTTPException(
            status_code=500, detail=f"Failed to save uploaded video: {exc}"
        ) from exc
    finally:
        await file.close()

    if total_bytes == 0:
        destination.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        job_manager.register_upload(
            file_id=file_id,
            original_filename=safe_name,
            stored_path=destination,
            file_size=total_bytes,
            content_type=file.content_type,
        )
    except RuntimeError as exc:
        destination.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return {
        "file_id": file_id,
        "filename": safe_name,
        "file_size": total_bytes,
        "upload_status": "uploaded",
    }


@app.post("/dub/{file_id}", status_code=202)
def start_dubbing(file_id: str, background_tasks: BackgroundTasks) -> dict:
    """Start the existing dubbing pipeline asynchronously for an uploaded video."""
    upload = job_manager.get_upload(file_id)
    if upload is None:
        raise HTTPException(status_code=404, detail=f"Uploaded file not found: {file_id}")

    input_path = Path(upload["stored_path"])
    if not input_path.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"Video file for ID '{file_id}' is missing from storage.",
        )

    config.ensure_directories()
    try:
        job = job_manager.create_job(
            file_id=file_id,
            original_filename=upload["filename"],
            input_path=input_path,
            jobs_dir=config.JOBS_DIR,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    job_id = job["job_id"]

    background_tasks.add_task(job_manager.run_job, job_id, process_video)

    return {
        "job_id": job_id,
        "file_id": file_id,
        "status": "pending",
        "current_stage": "queued",
    }


@app.get("/status/{job_id}")
def get_job_status(job_id: str) -> dict:
    """Return current processing status and stage for a dubbing job."""
    job = job_manager.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")

    output_path = job.get("output_video_path")
    output_available = bool(
        job["status"] == "completed"
        and output_path
        and Path(output_path).is_file()
    )

    return {
        "job_id": job["job_id"],
        "status": job["status"],
        "filename": job["filename"],
        "current_stage": job["current_stage"],
        "error": job["error"],
        "output_available": output_available,
    }


@app.get("/download/{job_id}")
def download_dubbed_video(job_id: str) -> FileResponse:
    """Download the final dubbed MP4 once a job has completed."""
    job = job_manager.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")

    if job["status"] == "failed":
        raise HTTPException(
            status_code=409,
            detail=f"Job '{job_id}' failed: {job['error'] or 'Unknown error'}",
        )
    if job["status"] != "completed":
        raise HTTPException(
            status_code=409,
            detail=f"Job '{job_id}' is not completed yet (status: {job['status']}).",
        )

    output_path = job.get("output_video_path")
    if not output_path or not Path(output_path).is_file():
        raise HTTPException(
            status_code=404,
            detail=f"Output video for job '{job_id}' is unavailable.",
        )

    stem = Path(job["filename"]).stem or job_id
    return FileResponse(
        path=output_path,
        media_type="video/mp4",
        filename=f"dubbed_{stem}.mp4",
    )
