import asyncio
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, Response
from fastapi import Path as PathParam
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from app.services.video_upload import storage

router = APIRouter(prefix="/api/videos", tags=["Video"])
slot = Lock()
JobId = Annotated[str, PathParam(pattern="^[a-f0-9]{32}$")]
TYPES = {
    ".mp4": {"video/mp4", "application/mp4", "application/octet-stream"},
    ".mov": {"video/quicktime", "video/mp4", "application/octet-stream"},
}
PRIVATE = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


def process(job: Path, rate: float):
    try:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "app.services.frame_extraction.worker",
                str(job),
                str(rate),
            ],
            check=True,
            timeout=120,
            env={**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
        )
    except subprocess.TimeoutExpired:
        storage.fail(job, "Processing timed out. Try a shorter clip.")
    except (OSError, subprocess.CalledProcessError):
        storage.fail(
            job, "Processing failed. Try a shorter clip or check server storage."
        )
    finally:
        try:
            (job / "source").unlink(missing_ok=True)
        finally:
            slot.release()


def store(file: UploadFile) -> Path:
    if file.size == 0:
        raise HTTPException(400, "The uploaded file is empty.")
    if file.size is None or file.size > storage.MAX_BYTES:
        raise HTTPException(413, "Video exceeds the server upload limit.")
    suffix = Path(file.filename or "").suffix.lower()
    if file.content_type not in TYPES.get(suffix, set()):
        raise HTTPException(415, "Choose an MP4 or MOV video.")
    header = file.file.read(16)
    # Some older QuickTime files begin with a movie or media atom.
    if len(header) < 12 or header[4:8] not in {
        b"ftyp",
        b"moov",
        b"mdat",
        b"wide",
        b"free",
    }:
        raise HTTPException(415, "Invalid MP4 or QuickTime container.")
    if header[4:8] == b"ftyp" and not header[8:12].startswith(
        (b"iso", b"mp4", b"MP4", b"qt  ", b"avc1", b"M4V", b"MSNV", b"dash", b"F4V")
    ):
        raise HTTPException(415, "Unsupported media container. Export as MP4 or MOV.")
    file.file.seek(0)
    try:
        job = storage.create_job()
    except ValueError as exc:
        raise HTTPException(507, str(exc)) from exc
    try:
        with (job / "source").open("xb") as destination:
            shutil.copyfileobj(file.file, destination, length=1024**2)
        storage.publish(job, status="processing", progress=0)
        return job
    except OSError:
        shutil.rmtree(job, ignore_errors=True)
        raise


@router.get("/limits")
def limits():
    return {
        "max_bytes": storage.MAX_BYTES,
        "max_samples": storage.MAX_SAMPLES,
        "retention_hours": storage.RETENTION_HOURS,
    }


# Declare the multipart body explicitly so we can check its length before parsing.
@router.post(
    "",
    status_code=202,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["file"],
                        "properties": {"file": {"type": "string", "format": "binary"}},
                    }
                }
            },
        }
    },
)
async def upload(
    request: Request,
    tasks: BackgroundTasks,
    sample_fps: float = Query(1, ge=0.1, le=10),
):
    # Require bounded, non-chunked requests before the multipart spool is created.
    length = request.headers.get("content-length", "")
    if (
        not length.isdecimal()
        or len(length) > 18
        or "transfer-encoding" in request.headers
    ):
        raise HTTPException(411, "A fixed Content-Length is required.")
    if int(length) > storage.MAX_BYTES + 65536:
        raise HTTPException(413, "Upload exceeds the server size limit.")
    if not slot.acquire(blocking=False):
        raise HTTPException(429, "Video processing is running. Please retry shortly.")
    queued = False
    try:
        async with (
            asyncio.timeout(120),
            request.form(max_files=1, max_fields=0) as form,
        ):
            file = form.get("file")
            if not isinstance(file, UploadFile):
                raise HTTPException(400, "Attach one video under the file field.")
            job = await run_in_threadpool(store, file)
        tasks.add_task(process, job, sample_fps)
        queued = True
        return {"id": job.name[4:]}
    except TimeoutError as exc:
        raise HTTPException(408, "Upload timed out. Try a smaller video.") from exc
    except OSError as exc:
        raise HTTPException(
            507, "Cannot save the upload. Check server storage."
        ) from exc
    finally:
        if not queued:
            slot.release()


def read_job(job_id: str):
    job = storage.ROOT / ("job-" + job_id)
    if job.is_symlink() or not (job / ".carespace").is_file():
        raise HTTPException(404, "Results are missing or expired.")
    try:
        return job, json.loads((job / "metadata.json").read_text(encoding="utf8"))
    except FileNotFoundError:
        raise HTTPException(404, "Results are missing or expired.") from None


@router.get("/{job_id}")
def status(job_id: JobId, response: Response):
    response.headers.update(PRIVATE)
    job, data = read_job(job_id)
    if data["status"] == "complete":
        result = storage.detection(job)
        if result["status"] != "idle":
            data["detection"] = result
    return data


@router.get("/{job_id}/frames/{index}")
def image(job_id: JobId, index: int, download: bool = False, annotated: bool = False):
    job, data = read_job(job_id)
    if data["status"] != "complete" or not 0 <= index < data["extracted_count"]:
        raise HTTPException(404, "Frame unavailable.")
    if annotated:
        job = job / "detection"
        if (
            not (job / "frames" / f"{index}.jpg").is_file()
            or storage.detection(job.parent)["status"] != "complete"
        ):
            raise HTTPException(404, "Annotated frame unavailable.")
    prefix = "annotated-" if annotated else ""
    return FileResponse(
        job / "frames" / f"{index}.jpg",
        media_type="image/jpeg",
        headers=PRIVATE,
        filename=f"{prefix}frame-{index + 1}.jpg" if download else None,
    )


@router.delete("/{job_id}", status_code=204)
def delete(job_id: JobId):
    with storage.lifecycle:
        job, data = read_job(job_id)
        if (
            data["status"] == "processing"
            or storage.detection(job)["status"] == "processing"
        ):
            raise HTTPException(409, "Wait until processing finishes.")
        shutil.rmtree(job, ignore_errors=False)


def detect_people(job: Path):
    output = job / "detection"
    try:
        subprocess.run(
            [sys.executable, "-m", "app.services.human_detection.worker", str(job)],
            check=True,
            timeout=300,
            env={**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
        )
    except subprocess.TimeoutExpired:
        storage.fail(output, "Human detection timed out. Try fewer frames.")
    except (OSError, subprocess.CalledProcessError):
        storage.fail(
            output,
            "Human detection failed. Check the model configuration and disk space.",
        )
    finally:
        slot.release()


@router.post("/{job_id}/detections", status_code=202)
def start_detection(job_id: JobId, tasks: BackgroundTasks):
    with storage.lifecycle:
        job, data = read_job(job_id)
        if data["status"] != "complete":
            raise HTTPException(
                409, "Complete extraction before running human detection."
            )
        if storage.detection(job)["status"] in ("processing", "complete"):
            raise HTTPException(
                409, "Detection already started. Refresh to view results."
            )
        if not slot.acquire(blocking=False):
            raise HTTPException(429, "Video processing is busy. Please retry shortly.")
        try:
            output = job / "detection"
            output.mkdir(exist_ok=True)
            storage.publish(output, status="processing", progress=0, processed=0)
            tasks.add_task(detect_people, job)
        except OSError as exc:
            slot.release()
            raise HTTPException(507, "Unable to save detection status.") from exc
    return {"status": "processing", "progress": 0, "processed": 0}
