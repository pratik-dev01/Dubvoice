import asyncio
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import BackgroundTasks, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from starlette.datastructures import Headers

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import api  # noqa: E402
import config  # noqa: E402
from database import Base  # noqa: E402
import models  # noqa: E402, F401
from job_manager import JobManager  # noqa: E402
from pipeline import extract_audio  # noqa: E402


def _make_upload(filename: str, content: bytes, content_type: str = "video/mp4") -> UploadFile:
    return UploadFile(
        file=io.BytesIO(content),
        filename=filename,
        headers=Headers({"content-type": content_type}),
    )


class Phase7APITests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        base = Path(self.tmpdir.name)
        self.input_dir = base / "input"
        self.output_dir = base / "output"
        self.jobs_dir = self.output_dir / "jobs"
        self.db_path = base / "test_dubvoice.db"
        self.engine = create_engine(
            f"sqlite:///{self.db_path}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(self.engine, "connect")
        def _fk_on(dbapi_conn, _rec):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        Base.metadata.create_all(bind=self.engine)
        session_factory = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.manager = JobManager(session_factory=session_factory)

        self.patchers = [
            patch.object(config, "INPUT_DIR", self.input_dir),
            patch.object(config, "OUTPUT_DIR", self.output_dir),
            patch.object(config, "JOBS_DIR", self.jobs_dir),
            patch.object(config, "MAX_UPLOAD_SIZE_BYTES", 10 * 1024 * 1024),
            patch.object(api, "job_manager", self.manager),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self):
        for p in self.patchers:
            p.stop()
        self.engine.dispose()
        self.tmpdir.cleanup()

    def test_health_check(self):
        self.assertEqual(
            api.health_check(),
            {"status": "ok", "service": "dubvoice-api"},
        )

    def test_upload_real_video_and_no_collisions(self):
        real_video = config.BACKEND_DIR / "input.mp4"
        data = real_video.read_bytes()

        res1 = asyncio.run(api.upload_video(_make_upload("clip.mp4", data, "video/mp4")))
        res2 = asyncio.run(api.upload_video(_make_upload("clip.mp4", data, "video/mp4")))

        self.assertNotEqual(res1["file_id"], res2["file_id"])
        self.assertEqual(res1["upload_status"], "uploaded")
        self.assertEqual(res1["file_size"], len(data))

        up1 = self.manager.get_upload(res1["file_id"])
        up2 = self.manager.get_upload(res2["file_id"])
        self.assertNotEqual(up1["stored_path"], up2["stored_path"])
        self.assertTrue(Path(up1["stored_path"]).is_file())
        self.assertTrue(Path(up2["stored_path"]).is_file())

    def test_upload_rejects_unsupported_extension(self):
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(api.upload_video(_make_upload("notes.txt", b"hello", "text/plain")))
        self.assertEqual(ctx.exception.status_code, 400)

    def test_upload_rejects_empty_file(self):
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(api.upload_video(_make_upload("empty.mp4", b"", "video/mp4")))
        self.assertEqual(ctx.exception.status_code, 400)
        if self.input_dir.exists():
            self.assertEqual(list(self.input_dir.iterdir()), [])

    def test_upload_rejects_oversized_file(self):
        with patch.object(config, "MAX_UPLOAD_SIZE_BYTES", 5):
            with self.assertRaises(HTTPException) as ctx:
                asyncio.run(api.upload_video(_make_upload("big.mp4", b"123456", "video/mp4")))
        self.assertEqual(ctx.exception.status_code, 413)
        if self.input_dir.exists():
            self.assertEqual(list(self.input_dir.iterdir()), [])

    def test_upload_accepts_content_type_with_parameters(self):
        res = asyncio.run(
            api.upload_video(
                _make_upload("codec.mp4", b"fake-mp4-bytes", 'video/mp4; codecs="avc1"')
            )
        )
        self.assertEqual(res["upload_status"], "uploaded")

    def test_upload_sanitizes_path_traversal(self):
        res = asyncio.run(api.upload_video(_make_upload("../../evil.mp4", b"fake-mp4-bytes", "video/mp4")))
        self.assertEqual(res["filename"], "evil.mp4")
        up = self.manager.get_upload(res["file_id"])
        self.assertEqual(Path(up["stored_path"]).parent, self.input_dir.resolve())

    def test_dub_missing_file_id_returns_404(self):
        with self.assertRaises(HTTPException) as ctx:
            api.start_dubbing("missing-id", BackgroundTasks())
        self.assertEqual(ctx.exception.status_code, 404)

    def test_status_invalid_job_returns_404(self):
        with self.assertRaises(HTTPException) as ctx:
            api.get_job_status("no-such-job")
        self.assertEqual(ctx.exception.status_code, 404)

    def test_full_job_lifecycle_status_download_and_isolation(self):
        up1 = asyncio.run(api.upload_video(_make_upload("first.mp4", b"video-1", "video/mp4")))
        up2 = asyncio.run(api.upload_video(_make_upload("second.mp4", b"video-2", "video/mp4")))

        bg1 = BackgroundTasks()
        bg2 = BackgroundTasks()
        j1 = api.start_dubbing(up1["file_id"], bg1)
        j2 = api.start_dubbing(up2["file_id"], bg2)

        self.assertEqual(j1["status"], "pending")
        self.assertNotEqual(j1["job_id"], j2["job_id"])

        # Download before completion must return 409.
        with self.assertRaises(HTTPException) as ctx:
            api.download_dubbed_video(j1["job_id"])
        self.assertEqual(ctx.exception.status_code, 409)

        def fake_processor(input_path: Path, output_dir: Path, progress_callback):
            progress_callback("rendering_video")
            out_video = output_dir / "dubbed_video.mp4"
            out_video.write_bytes(b"dubbed:" + input_path.read_bytes())
            return {"output_video_path": str(out_video)}

        self.manager.run_job(j1["job_id"], processor=fake_processor)
        self.manager.run_job(j2["job_id"], processor=fake_processor)

        s1 = api.get_job_status(j1["job_id"])
        s2 = api.get_job_status(j2["job_id"])
        self.assertEqual(s1["status"], "completed")
        self.assertTrue(s1["output_available"])
        self.assertEqual(s2["status"], "completed")

        # Verify isolated output files belong to the right job.
        dl1 = api.download_dubbed_video(j1["job_id"])
        dl2 = api.download_dubbed_video(j2["job_id"])
        self.assertIsInstance(dl1, FileResponse)
        self.assertNotEqual(dl1.path, dl2.path)
        self.assertEqual(Path(dl1.path).read_bytes(), b"dubbed:video-1")
        self.assertEqual(Path(dl2.path).read_bytes(), b"dubbed:video-2")

    def test_failed_pipeline_sets_failed_status_and_blocks_download(self):
        up = asyncio.run(api.upload_video(_make_upload("broken.mp4", b"bad-data", "video/mp4")))
        job = api.start_dubbing(up["file_id"], BackgroundTasks())

        def failing_processor(input_path: Path, output_dir: Path, progress_callback):
            progress_callback("transcribing")
            raise RuntimeError("Whisper failed")

        self.manager.run_job(job["job_id"], processor=failing_processor)

        status = api.get_job_status(job["job_id"])
        self.assertEqual(status["status"], "failed")
        self.assertFalse(status["output_available"])
        self.assertIn("Whisper failed", status["error"])

        with self.assertRaises(HTTPException) as ctx:
            api.download_dubbed_video(job["job_id"])
        self.assertEqual(ctx.exception.status_code, 409)

    def test_extract_audio_from_real_input_video(self):
        real_video = config.BACKEND_DIR / "input.mp4"
        out_wav = Path(self.tmpdir.name) / "extracted.wav"
        result = extract_audio(real_video, out_wav)
        self.assertEqual(result, out_wav)
        self.assertTrue(out_wav.is_file())
        self.assertGreater(out_wav.stat().st_size, 100000)


if __name__ == "__main__":
    unittest.main()
