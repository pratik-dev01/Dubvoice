import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import api  # noqa: E402
import config  # noqa: E402
from database import Base  # noqa: E402
from job_manager import JobManager  # noqa: E402
from models import DubbingJob, Video  # noqa: E402


def _make_session_factory(db_path: Path):
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    return engine, sessionmaker(autocommit=False, autoflush=False, bind=engine)


class DatabasePersistenceTests(unittest.TestCase):
    def test_schema_tables_fk_and_status_constraint(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "schema.db"
            engine, SessionFactory = _make_session_factory(db_path)
            try:
                tables = set(inspect(engine).get_table_names())
                self.assertEqual(tables, {"videos", "dubbing_jobs"})

                # Foreign key violation must be rejected.
                with SessionFactory() as db:
                    db.add(
                        DubbingJob(
                            id="job-orphan",
                            video_id="missing-video",
                            status="pending",
                        )
                    )
                    with self.assertRaises(IntegrityError):
                        db.commit()
                    db.rollback()

                # Invalid status must be rejected by CHECK constraint.
                with SessionFactory() as db:
                    db.add(
                        Video(
                            id="vid-1",
                            original_filename="a.mp4",
                            stored_filename="vid-1.mp4",
                            file_path="/tmp/vid-1.mp4",
                            file_size=123,
                        )
                    )
                    db.commit()
                    db.add(
                        DubbingJob(
                            id="job-bad-status",
                            video_id="vid-1",
                            status="unknown_state",
                        )
                    )
                    with self.assertRaises(IntegrityError):
                        db.commit()
                    db.rollback()
            finally:
                engine.dispose()

    def test_persistence_across_subprocess_restart(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            db_path = base / "restart.db"
            input_dir = base / "input"
            output_dir = base / "output"
            jobs_dir = output_dir / "jobs"

            env = os.environ.copy()
            env["DUBVOICE_DB_PATH"] = str(db_path)
            env["DUBVOICE_INPUT_DIR"] = str(input_dir)
            env["DUBVOICE_OUTPUT_DIR"] = str(output_dir)
            env["DUBVOICE_JOBS_DIR"] = str(jobs_dir)

            # Process 1: upload video, create & complete a job, create & fail a job.
            proc1_script = """
import sys
from pathlib import Path
from fastapi.testclient import TestClient

sys.path.insert(0, 'backend/src')
import api, config
from database import init_db

init_db()
client = TestClient(api.app)

r_up = client.post('/upload', files={'file': ('demo.mp4', b'video-bytes', 'video/mp4')})
assert r_up.status_code == 200, r_up.text
file_id = r_up.json()['file_id']

# Create and complete job 1.
up = api.job_manager.get_upload(file_id)
j1 = api.job_manager.create_job(file_id, up['filename'], Path(up['stored_path']), config.JOBS_DIR)
def ok_proc(inp, out_dir, cb):
    cb('rendering_video')
    out = out_dir / 'dubbed_video.mp4'
    out.write_bytes(b'final-hindi-mp4')
    return {'output_video_path': str(out)}
api.job_manager.run_job(j1['job_id'], processor=ok_proc)

# Create and fail job 2.
j2 = api.job_manager.create_job(file_id, up['filename'], Path(up['stored_path']), config.JOBS_DIR)
def fail_proc(inp, out_dir, cb):
    cb('translating')
    raise RuntimeError('model crash')
api.job_manager.run_job(j2['job_id'], processor=fail_proc)

print(f"{file_id}|{j1['job_id']}|{j2['job_id']}")
"""
            p1 = subprocess.run(
                [sys.executable, "-c", proc1_script],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            file_id, job_ok_id, job_fail_id = p1.stdout.strip().splitlines()[-1].split("|")

            # Process 2 (fresh interpreter = full server restart): verify DB & download!
            proc2_script = f"""
import sys
from fastapi.testclient import TestClient

sys.path.insert(0, 'backend/src')
import api
from database import init_db

init_db()
client = TestClient(api.app)

# Video record survived restart.
upload = api.job_manager.get_upload('{file_id}')
assert upload is not None and upload['filename'] == 'demo.mp4', upload

# Completed job survived restart and is downloadable.
r_ok = client.get('/status/{job_ok_id}')
assert r_ok.status_code == 200, r_ok.text
s_ok = r_ok.json()
assert s_ok['status'] == 'completed' and s_ok['output_available'] is True, s_ok

r_dl = client.get('/download/{job_ok_id}')
assert r_dl.status_code == 200, r_dl.text
assert r_dl.content == b'final-hindi-mp4'

# Failed job and error message survived restart.
r_fail = client.get('/status/{job_fail_id}')
assert r_fail.status_code == 200, r_fail.text
s_fail = r_fail.json()
assert s_fail['status'] == 'failed' and 'model crash' in s_fail['error'], s_fail
assert s_fail['output_available'] is False

print('RESTART_PERSISTENCE_OK')
"""
            p2 = subprocess.run(
                [sys.executable, "-c", proc2_script],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("RESTART_PERSISTENCE_OK", p2.stdout)

    def test_video_job_relationship_and_timestamps(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            db_path = base / "rel.db"
            engine, SessionFactory = _make_session_factory(db_path)
            try:
                jm = JobManager(session_factory=SessionFactory, jobs_dir=base / "jobs")
                video_path = base / "vid.mp4"
                video_path.write_bytes(b"mp4")
                jm.register_upload("v1", "sample.mp4", video_path, 3)

                j = jm.create_job("v1", "sample.mp4", video_path, base / "jobs")
                self.assertEqual(j["status"], "pending")
                self.assertIsNotNone(j["created_at"])
                self.assertIsNone(j["started_at"])

                def proc(inp, out_dir, cb):
                    cb("transcribing")
                    out = out_dir / "dubbed_video.mp4"
                    out.write_bytes(b"done")
                    return {"output_video_path": str(out)}

                jm.run_job(j["job_id"], processor=proc)

                with SessionFactory() as db:
                    video = db.get(Video, "v1")
                    self.assertEqual(len(video.jobs), 1)
                    db_job = video.jobs[0]
                    self.assertEqual(db_job.status, "completed")
                    self.assertIsNotNone(db_job.started_at)
                    self.assertIsNotNone(db_job.completed_at)
                    self.assertTrue(db_job.output_path.endswith("dubbed_video.mp4"))
            finally:
                engine.dispose()


if __name__ == "__main__":
    unittest.main()
