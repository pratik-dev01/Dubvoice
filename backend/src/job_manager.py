import threading
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from pipeline import process_video

ProcessorFunc = Callable[[Path, Path, Callable[[str], None]], dict]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobManager:
    """Thread-safe in-memory registry for uploaded files and dubbing jobs.

    Limitation: state lives in memory only and is lost when the server restarts.
    Phase 8 will replace this with SQLite/SQLAlchemy persistence.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._uploads: dict[str, dict] = {}
        self._jobs: dict[str, dict] = {}

    def register_upload(
        self,
        file_id: str,
        original_filename: str,
        stored_path: Path,
        file_size: int,
        content_type: str | None = None,
    ) -> dict:
        record = {
            "file_id": file_id,
            "filename": original_filename,
            "stored_path": str(stored_path),
            "file_size": file_size,
            "content_type": content_type,
            "uploaded_at": _utc_now_iso(),
        }
        with self._lock:
            self._uploads[file_id] = record
        return dict(record)

    def get_upload(self, file_id: str) -> dict | None:
        with self._lock:
            record = self._uploads.get(file_id)
            return dict(record) if record is not None else None

    def create_job(
        self,
        file_id: str,
        original_filename: str,
        input_path: Path,
        jobs_dir: Path,
    ) -> dict:
        job_id = str(uuid.uuid4())
        output_dir = (jobs_dir / job_id).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        job = {
            "job_id": job_id,
            "file_id": file_id,
            "filename": original_filename,
            "input_path": str(input_path),
            "output_dir": str(output_dir),
            "status": "pending",
            "current_stage": "queued",
            "error": None,
            "output_video_path": None,
            "created_at": _utc_now_iso(),
            "started_at": None,
            "completed_at": None,
        }
        with self._lock:
            self._jobs[job_id] = job
        return dict(job)

    def get_job(self, job_id: str) -> dict | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job is not None else None

    def _update_job(self, job_id: str, **updates) -> None:
        with self._lock:
            if job_id in self._jobs:
                self._jobs[job_id].update(updates)

    def run_job(
        self,
        job_id: str,
        processor: ProcessorFunc = process_video,
    ) -> None:
        """Execute a dubbing job and track its lifecycle states."""
        job = self.get_job(job_id)
        if job is None:
            return

        self._update_job(
            job_id,
            status="processing",
            current_stage="starting",
            started_at=_utc_now_iso(),
            error=None,
        )

        def on_progress(stage: str) -> None:
            self._update_job(job_id, current_stage=stage)

        try:
            result = processor(
                Path(job["input_path"]),
                Path(job["output_dir"]),
                on_progress,
            )
            output_video_path = result.get("output_video_path")
            if not output_video_path or not Path(output_video_path).is_file():
                raise RuntimeError("Pipeline finished without producing a valid MP4 file.")

            self._update_job(
                job_id,
                status="completed",
                current_stage="completed",
                output_video_path=str(output_video_path),
                completed_at=_utc_now_iso(),
            )
        except Exception as exc:
            self._update_job(
                job_id,
                status="failed",
                current_stage="failed",
                error=str(exc),
                completed_at=_utc_now_iso(),
            )
