"""Authenticated upload and background-job API for a self-hosted Clipper worker.

Run with: uvicorn worker.clipper_worker.api:app --host 0.0.0.0 --port 8000
Set CLIPPER_API_TOKEN and CLIPPER_DATA_DIR before starting.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import subprocess
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse

from .pipeline import process_video

DATA_DIR = Path(os.environ.get("CLIPPER_DATA_DIR", "clipper-data")).resolve()
UPLOAD_DIR = DATA_DIR / "uploads"
OUTPUT_DIR = DATA_DIR / "outputs"
DB_PATH = DATA_DIR / "jobs.sqlite3"
MAX_UPLOAD_BYTES = int(os.environ.get("CLIPPER_MAX_UPLOAD_BYTES", str(500 * 1024 * 1024)))
MAX_DURATION_SECONDS = int(os.environ.get("CLIPPER_MAX_DURATION_SECONDS", "7200"))
MAX_ACTIVE_JOBS = int(os.environ.get("CLIPPER_MAX_ACTIVE_JOBS", "1"))
KEEP_SOURCE = os.environ.get("CLIPPER_KEEP_SOURCE", "false").lower() == "true"
ALLOWED_SUFFIXES = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}

app = FastAPI(title="Clipper Worker API", version="0.1.0")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def _db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _init_db() -> None:
    with _db() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                error TEXT,
                report_json TEXT
            )
        """)


@app.on_event("startup")
def startup() -> None:
    if not os.environ.get("CLIPPER_API_TOKEN"):
        raise RuntimeError("CLIPPER_API_TOKEN must be configured before starting the worker API.")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    _init_db()


def require_token(authorization: str | None = Header(default=None)) -> None:
    expected = os.environ.get("CLIPPER_API_TOKEN")
    if not expected:
        raise HTTPException(status_code=503, detail="Worker API is not configured.")
    supplied = authorization.removeprefix("Bearer ").strip() if authorization else ""
    import hmac
    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Invalid worker API token.")


def _probe_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        raise ValueError("Uploaded file is not a readable video.")
    try:
        duration = float(result.stdout.strip())
    except ValueError as exc:
        raise ValueError("Could not determine video duration.") from exc
    if duration <= 0 or duration > MAX_DURATION_SECONDS:
        raise ValueError(f"Video duration must be between 0 and {MAX_DURATION_SECONDS} seconds.")
    return duration


def _run_job(job_id: str, source: Path, model: str, top: int) -> None:
    output = OUTPUT_DIR / job_id
    with _db() as connection:
        connection.execute("UPDATE jobs SET status='processing', updated_at=? WHERE id=?", (_now(), job_id))
    try:
        report = process_video(source, output, model_size=model, top_n=top, render=True)
        report_path = output / "clipper-report.json"
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        with _db() as connection:
            connection.execute(
                "UPDATE jobs SET status='completed', updated_at=?, report_json=? WHERE id=?",
                (_now(), json.dumps(report, ensure_ascii=False), job_id),
            )
    except Exception as exc:
        with _db() as connection:
            connection.execute(
                "UPDATE jobs SET status='failed', updated_at=?, error=? WHERE id=?",
                (_now(), str(exc)[:1000], job_id),
            )
    finally:
        if not KEEP_SOURCE:
            source.unlink(missing_ok=True)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "clipper-worker"}


@app.post("/jobs", status_code=202, dependencies=[Depends(require_token)])
async def create_job(
    background_tasks: BackgroundTasks,
    video: UploadFile = File(...),
    model: str = "base",
    top: int = 5,
) -> dict[str, Any]:
    if model not in {"tiny", "base", "small", "medium", "large-v3"}:
        raise HTTPException(status_code=422, detail="Unsupported transcription model.")
    if top < 1 or top > 20:
        raise HTTPException(status_code=422, detail="top must be between 1 and 20.")
    suffix = Path(video.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=415, detail="Unsupported video extension.")
    job_id = uuid.uuid4().hex
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(video.filename or "video").name)[:120]
    source = UPLOAD_DIR / f"{job_id}{suffix}"
    size = 0
    try:
        with source.open("wb") as destination:
            while chunk := await video.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="Video exceeds the configured upload limit.")
                destination.write(chunk)
        if size == 0:
            raise HTTPException(status_code=400, detail="Uploaded video is empty.")
        duration = _probe_duration(source)
    except HTTPException:
        source.unlink(missing_ok=True)
        raise
    except ValueError as exc:
        source.unlink(missing_ok=True)
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except Exception:
        source.unlink(missing_ok=True)
        raise

    now = _now()
    with _db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        active_count = connection.execute(
            "SELECT COUNT(*) FROM jobs WHERE status IN ('queued', 'processing')"
        ).fetchone()[0]
        if active_count >= MAX_ACTIVE_JOBS:
            source.unlink(missing_ok=True)
            raise HTTPException(status_code=429, detail="Clipper is at its active job limit. Try again later.")
        connection.execute(
            "INSERT INTO jobs(id, filename, status, created_at, updated_at) VALUES(?,?,?,?,?)",
            (job_id, safe_name, "queued", now, now),
        )
    background_tasks.add_task(_run_job, job_id, source, model, top)
    return {"id": job_id, "filename": safe_name, "status": "queued", "duration_seconds": round(duration, 3)}


@app.get("/jobs/{job_id}", dependencies=[Depends(require_token)])
def get_job(job_id: str) -> dict[str, Any]:
    with _db() as connection:
        row = connection.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    result = dict(row)
    if result.get("report_json"):
        full_report = json.loads(result.pop("report_json"))
        result["report"] = {
            "engine": full_report.get("engine"),
            "candidate_count": full_report.get("candidate_count", 0),
            "selected_count": full_report.get("selected_count", 0),
            "clips": full_report.get("clips", []),
        }
    else:
        result.pop("report_json", None)
    return result


@app.get("/jobs/{job_id}/files/{filename}", dependencies=[Depends(require_token)])
def download_job_file(job_id: str, filename: str):
    if Path(filename).name != filename or filename in {".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid file name.")
    if Path(filename).suffix.lower() not in {".mp4", ".srt", ".vtt", ".json"}:
        raise HTTPException(status_code=415, detail="File type is not downloadable.")
    with _db() as connection:
        row = connection.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if row["status"] != "completed":
        raise HTTPException(status_code=409, detail="Job output is not ready.")
    path = OUTPUT_DIR / job_id / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Output file not found.")
    return FileResponse(path, filename=filename)
