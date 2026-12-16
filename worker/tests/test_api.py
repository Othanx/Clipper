import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

from worker.clipper_worker import api


class WorkerApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.env = patch.dict(os.environ, {
            "CLIPPER_DATA_DIR": str(root),
            "CLIPPER_API_TOKEN": "test-secret",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        api.DATA_DIR = root
        api.UPLOAD_DIR = root / "uploads"
        api.OUTPUT_DIR = root / "outputs"
        api.DB_PATH = root / "jobs.sqlite3"
        api._init_db()

    def test_token_rejects_missing_and_accepts_valid(self):
        with patch.dict(os.environ, {"CLIPPER_API_TOKEN": "test-secret"}):
            with self.assertRaises(HTTPException) as error:
                api.require_token(None)
            self.assertEqual(error.exception.status_code, 401)
            api.require_token("Bearer test-secret")

    def test_duration_probe_rejects_invalid_media(self):
        with patch("worker.clipper_worker.api.subprocess.run") as run:
            run.return_value.returncode = 1
            run.return_value.stdout = ""
            run.return_value.stderr = "invalid"
            with self.assertRaises(ValueError):
                api._probe_duration(Path("bad.mp4"))

    def test_job_runner_persists_failure_state(self):
        source = self.temp.name
        with api._db() as connection:
            connection.execute(
                "INSERT INTO jobs(id,filename,status,created_at,updated_at) VALUES(?,?,?,?,?)",
                ("job-1", "sample.mp4", "queued", "now", "now"),
            )
        with patch("worker.clipper_worker.api.process_video", side_effect=RuntimeError("test failure")):
            api._run_job("job-1", Path(source) / "video.mp4", "tiny", 1)
        with api._db() as connection:
            row = connection.execute("SELECT status,error FROM jobs WHERE id='job-1'").fetchone()
        self.assertEqual(row["status"], "failed")
        self.assertEqual(row["error"], "test failure")


    def test_job_status_returns_compact_clip_summary(self):
        import json
        with api._db() as connection:
            connection.execute(
                "INSERT INTO jobs(id,filename,status,created_at,updated_at,report_json) VALUES(?,?,?,?,?,?)",
                ("job-compact", "sample.mp4", "completed", "now", "now",
                 json.dumps({"engine": "test", "transcript": {"segments": ["private large transcript"]},
                             "candidate_count": 4, "selected_count": 1,
                             "clips": [{"file": "clip-01.mp4"}]})),
            )
        result = api.get_job("job-compact")
        self.assertEqual(result["report"]["clips"], [{"file": "clip-01.mp4"}])
        self.assertNotIn("transcript", result["report"])


if __name__ == "__main__":
    unittest.main()
