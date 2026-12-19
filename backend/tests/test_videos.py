import json
import os
import subprocess
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.services.video_upload import storage


class VideoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        with tempfile.TemporaryDirectory() as tmp:

            def generate(name, *args):
                path = Path(tmp) / name
                subprocess.run(
                    [
                        "ffmpeg",
                        "-loglevel",
                        "error",
                        "-f",
                        "lavfi",
                        "-i",
                        "testsrc2=s=160x96:r=4:d=2",
                        *args,
                        "-c:v",
                        "mpeg4",
                        str(path),
                    ],
                    check=True,
                )
                return path.read_bytes()

            cls.mp4 = generate("tiny.mp4")
            cls.mov = generate(
                "gap.mov", "-vf", r"setpts=if(lt(N\,4)\,N\,N+2)+5", "-fps_mode", "vfr"
            )
            cls.times = json.loads(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_entries",
                        "frame=pts_time",
                        "-of",
                        "json",
                        str(Path(tmp) / "gap.mov"),
                    ]
                )
            )["frames"]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = patch.object(storage, "ROOT", Path(tmp.name))
        root.start()
        self.addCleanup(root.stop)

    def upload(self, payload, name="clip.mp4", mime="video/mp4", rate=1):
        return self.client.post(
            "/api/videos",
            params={"sample_fps": rate},
            files={"file": (name, payload, mime)},
        )

    def result(self, response):
        self.assertEqual(response.status_code, 202, response.text)
        job_id = response.json()["id"]
        job = storage.ROOT / ("job-" + job_id)
        self.assertFalse((job / "source").exists())
        path = "/api/videos/" + job_id
        data = self.client.get(path).json()
        self.assertEqual(data, json.loads((job / "metadata.json").read_text()))
        return path, data

    def test_mp4_sampling_and_download(self):
        path, data = self.result(self.upload(self.mp4, "../../unsafe.mp4", rate=2))
        self.assertEqual(data["status"], "complete", data)
        self.assertEqual(
            [
                data[k]
                for k in (
                    "duration_seconds",
                    "fps",
                    "width",
                    "height",
                    "total_frames",
                    "extracted_count",
                )
            ],
            [2, 4, 160, 96, 8, 4],
        )
        self.assertEqual(
            [f["timestamp_seconds"] for f in data["frames"]], [0, 0.5, 1, 1.5]
        )
        image = self.client.get(path + "/frames/2?download=true")
        self.assertIn("attachment", image.headers["content-disposition"])
        self.assertEqual(
            cv2.imdecode(np.frombuffer(image.content, np.uint8), 1).shape, (96, 160, 3)
        )
        for index in [-1, 4]:
            self.assertEqual(self.client.get(f"{path}/frames/{index}").status_code, 404)
        self.assertEqual(self.client.delete(path).status_code, 204)
        self.assertEqual(self.client.get(path).status_code, 404)

    def test_mov_variable_rate_and_nonzero_pts(self):
        _, data = self.result(
            self.upload(self.mov, "test.MOV", "video/quicktime", rate=10)
        )
        self.assertEqual(data["status"], "complete", data)
        expected = [float(f["pts_time"]) for f in self.times]
        self.assertGreater(expected[0], 0)
        self.assertEqual([f["timestamp_seconds"] for f in data["frames"]], expected)
        for f in data["frames"]:
            self.assertEqual(
                f["pts"] * Fraction(f["time_base"]), f["timestamp_seconds"]
            )
        _, sparse = self.result(self.upload(self.mov, "test.mov", "video/quicktime"))
        self.assertEqual(
            [f["timestamp_seconds"] for f in sparse["frames"]][:2], [1.25, 2.75]
        )

    def test_reject_empty_and_missing(self):
        self.assertEqual(self.upload(b"").status_code, 400)
        self.assertEqual(self.client.post("/api/videos").status_code, 400)

    def test_invalid_type_signature_and_rate(self):
        self.assertEqual(self.upload(self.mp4, "bad.exe").status_code, 415)
        self.assertEqual(self.upload(self.mp4, mime="text/plain").status_code, 415)
        self.assertEqual(self.upload(b"invalid video").status_code, 415)
        for rate in [0, 11]:
            self.assertEqual(self.upload(self.mp4, rate=rate).status_code, 422)
        self.assertFalse(list(storage.ROOT.iterdir()))

    def test_size_limit(self):
        with patch.object(storage, "MAX_BYTES", 100):
            for size in (101, 70000):
                self.assertEqual(self.upload(b"x" * size).status_code, 413)

    def test_unreadable_container(self):
        path, data = self.result(self.upload(self.mp4[:40]))
        self.assertEqual(data["status"], "failed")
        self.assertEqual(self.client.get(path + "/frames/0").status_code, 404)
        self.assertFalse(list(storage.ROOT.glob("*/frames")))

    def test_worker_timeout_and_recovery(self):
        with patch(
            "app.routes.videos.subprocess.run",
            side_effect=subprocess.TimeoutExpired("worker", 120),
        ):
            _, data = self.result(self.upload(self.mp4))
            self.assertIn("timed out", data["error"])
        _, data = self.result(self.upload(self.mp4))
        self.assertEqual(data["status"], "complete")

    def test_expiry_on_upload(self):
        path, _ = self.result(self.upload(self.mp4))
        marker = next(storage.ROOT.glob("*/.carespace"))
        os.utime(marker, (0, 0))
        self.result(self.upload(self.mp4))
        self.assertEqual(self.client.get(path).status_code, 404)

    def test_recover_interrupted_job(self):
        job = storage.create_job()
        (job / "source").write_bytes(self.mp4)
        (job / "frames").mkdir()
        storage.publish(job, status="processing", progress=10)
        storage.sweep(recover=True)
        self.assertFalse((job / "source").exists())
        self.assertFalse((job / "frames").exists())
        self.assertEqual(
            json.loads((job / "metadata.json").read_text())["status"], "failed"
        )

    def test_storage_failure(self):
        with patch.object(
            storage, "create_job", side_effect=OSError("private server path")
        ):
            response = self.upload(self.mp4)
            self.assertEqual(response.status_code, 507)
            self.assertNotIn("private server path", response.text)
