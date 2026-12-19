"""Local storage for a single API instance. No client-controlled paths."""

import json
import os
import shutil
import time
from pathlib import Path
from threading import RLock
from uuid import uuid4

from dotenv import load_dotenv

load_dotenv()
ROOT = Path(os.getenv("VIDEO_OUTPUT_DIR", "uploads")).expanduser().resolve()
MAX_BYTES = int(os.getenv("MAX_UPLOAD_MB", "100")) * 1024**2
MAX_SAMPLES = 300
RETENTION_HOURS = int(os.getenv("VIDEO_RETENTION_HOURS", "24"))
if MAX_BYTES <= 0 or RETENTION_HOURS <= 0:
    raise ValueError("Upload size and retention must be positive")


lifecycle = RLock()


def detection(job: Path):
    try:
        return json.loads(
            (job / "detection" / "metadata.json").read_text(encoding="utf8")
        )
    except FileNotFoundError:
        return {"status": "idle"}


def sweep(recover: bool = False) -> int:
    with lifecycle:
        return _sweep(recover)


def _sweep(recover: bool) -> int:
    # Only remove expired jobs carrying our marker inside the configured root.
    count = 0
    for job in ROOT.glob("job-" + "[0-9a-f]" * 32):
        marker = job / ".carespace"
        if job.is_symlink() or not marker.is_file():
            continue
        try:
            age = time.time() - marker.stat().st_mtime
        except FileNotFoundError:
            continue
        if age > RETENTION_HOURS * 3600 and (
            recover or detection(job)["status"] != "processing"
        ):
            shutil.rmtree(job, ignore_errors=True)
        elif recover:
            # This instance owns its root exclusively. An incomplete job at
            # startup was interrupted and will never receive another update.
            (job / "source").unlink(missing_ok=True)
            if detection(job)["status"] == "processing":
                fail(job / "detection", "Detection interrupted. Please retry.")
            metadata = job / "metadata.json"
            if (
                not metadata.exists()
                or json.loads(metadata.read_text())["status"] == "processing"
            ):
                fail(job, "Processing was interrupted. Please upload the video again.")
        if job.exists():
            count += 1
    return count


def create_job() -> Path:
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    if sweep() >= 10:
        raise ValueError("Storage is full. Delete earlier results or wait for expiry.")
    job = ROOT / ("job-" + uuid4().hex)
    job.mkdir(mode=0o700)
    (job / ".carespace").touch()
    return job


def publish(job: Path, **metadata):
    temporary = job / "metadata.tmp"
    temporary.write_text(json.dumps(metadata, allow_nan=False), encoding="utf8")
    temporary.replace(job / "metadata.json")


def fail(job: Path, message: str):
    shutil.rmtree(job / "frames", ignore_errors=True)
    publish(job, status="failed", error=message)
