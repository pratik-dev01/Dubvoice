import uuid
from collections.abc import Callable
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload, sessionmaker

import config
from database import SessionLocal
from models import DubbingJob, Video, utc_now
from pipeline import process_video

ProcessorFunc = Callable[[Path, Path, Callable[[str], None]], dict]


def _video_to_dict(video: Video) -> dict:
    return {
        "file_id": video.id,
        "filename": video.original_filename,
        "stored_filename": video.stored_filename,
        "stored_path": video.file_path,
        "file_size": video.file_size,
        "upload_status": video.upload_status,
        "uploaded_at": video.created_at.isoformat() if video.created_at else None,
    }


def _job_to_dict(job: DubbingJob, jobs_dir: Path | None = None) -> dict:
    base_jobs_dir = jobs_dir if jobs_dir is not None else config.JOBS_DIR
    return {
        "job_id": job.id,
        "file_id": job.video_id,
        "filename": job.video.original_filename if job.video else None,
        "input_path": job.video.file_path if job.video else None,
        "output_dir": str((base_jobs_dir / job.id).resolve()),
        "status": job.status,
        "current_stage": job.current_stage,
        "error": job.error_message,
        "output_video_path": job.output_path,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


class JobManager:
    """SQLite-backed manager for uploaded videos and dubbing jobs.

    Each method opens a short-lived SQLAlchemy session and closes it before
    returning, so sessions are never shared across FastAPI threads.
    """

    def __init__(
        self,
        session_factory: sessionmaker[Session] = SessionLocal,
        jobs_dir: Path | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._jobs_dir = jobs_dir

    def _resolve_jobs_dir(self, override: Path | None = None) -> Path:
        if override is not None:
            return override
        if self._jobs_dir is not None:
            return self._jobs_dir
        return config.JOBS_DIR

    def register_upload(
        self,
        file_id: str,
        original_filename: str,
        stored_path: Path,
        file_size: int,
        content_type: str | None = None,  # kept for backwards compatibility
    ) -> dict:
        del content_type
        video = Video(
            id=file_id,
            original_filename=original_filename,
            stored_filename=stored_path.name,
            file_path=str(stored_path),
            file_size=file_size,
            upload_status="uploaded",
            created_at=utc_now(),
        )
        try:
            with self._session_factory() as db:
                db.add(video)
                db.commit()
                db.refresh(video)
                return _video_to_dict(video)
        except SQLAlchemyError as exc:
            raise RuntimeError(f"Failed to save video record: {exc}") from exc

    def get_upload(self, file_id: str) -> dict | None:
        try:
            with self._session_factory() as db:
                video = db.get(Video, file_id)
                return _video_to_dict(video) if video is not None else None
        except SQLAlchemyError as exc:
            raise RuntimeError(f"Failed to query video record '{file_id}': {exc}") from exc

    def create_job(
        self,
        file_id: str,
        original_filename: str,
        input_path: Path,
        jobs_dir: Path | None = None,
    ) -> dict:
        del original_filename, input_path
        resolved_jobs_dir = self._resolve_jobs_dir(jobs_dir)
        job_id = str(uuid.uuid4())
        output_dir = (resolved_jobs_dir / job_id).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)

        job = DubbingJob(
            id=job_id,
            video_id=file_id,
            status="pending",
            current_stage="queued",
            created_at=utc_now(),
        )
        try:
            with self._session_factory() as db:
                db.add(job)
                db.commit()
                created = (
                    db.query(DubbingJob)
                    .options(joinedload(DubbingJob.video))
                    .filter(DubbingJob.id == job_id)
                    .one()
                )
                return _job_to_dict(created, jobs_dir=resolved_jobs_dir)
        except SQLAlchemyError as exc:
            raise RuntimeError(f"Failed to create dubbing job record: {exc}") from exc

    def get_job(self, job_id: str) -> dict | None:
        try:
            with self._session_factory() as db:
                job = (
                    db.query(DubbingJob)
                    .options(joinedload(DubbingJob.video))
                    .filter(DubbingJob.id == job_id)
                    .one_or_none()
                )
                return _job_to_dict(job, jobs_dir=self._resolve_jobs_dir()) if job is not None else None
        except SQLAlchemyError as exc:
            raise RuntimeError(f"Failed to query job record '{job_id}': {exc}") from exc

    def _update_job(self, job_id: str, **updates) -> None:
        try:
            with self._session_factory() as db:
                job = db.get(DubbingJob, job_id)
                if job is None:
                    return
                for field, value in updates.items():
                    setattr(job, field, value)
                db.commit()
        except SQLAlchemyError as exc:
            raise RuntimeError(f"Failed to update job '{job_id}': {exc}") from exc

    def run_job(
        self,
        job_id: str,
        processor: ProcessorFunc = process_video,
    ) -> None:
        """Execute a dubbing job and persist lifecycle transitions in SQLite."""
        job = self.get_job(job_id)
        if job is None:
            return

        self._update_job(
            job_id,
            status="processing",
            current_stage="starting",
            started_at=utc_now(),
            error_message=None,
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
                output_path=str(output_video_path),
                completed_at=utc_now(),
            )
        except Exception as exc:
            self._update_job(
                job_id,
                status="failed",
                current_stage="failed",
                error_message=str(exc),
                completed_at=utc_now(),
            )
