"""Real YOLOX inference using the checksum-pinned OpenCV pedestrian sample."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
from fastapi.testclient import TestClient

from app.main import app
from app.services.human_detection.assets import MODEL, SAMPLE
from app.services.human_detection.detector import DetectionError, PersonDetector
from app.services.tracking.tracker import Tracker
from app.services.video_upload import storage


class PersonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not SAMPLE.is_file() or not MODEL.is_file():
            raise RuntimeError(
                "Run python -m app.services.human_detection.assets --test-video first"
            )
        video = cv2.VideoCapture(str(SAMPLE))
        cls.frames = [video.read()[1] for _ in range(15)]
        video.release()
        cls.detector = PersonDetector()
        cls.client = TestClient(app)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = patch.object(storage, "ROOT", Path(tmp.name))
        root.start()
        self.addCleanup(root.stop)

    def test_zero_one_and_multiple(self):
        image = self.frames[0]
        self.assertEqual(self.detector.detect(image[340:, :]), [])
        self.assertEqual(len(self.detector.detect(image[90:400, 375:600])), 1)
        people = self.detector.detect(image)
        self.assertEqual([p["detection_id"] for p in people], [1, 2, 3])
        for person in people:
            self.assertTrue(self.detector.confidence <= person["confidence"] <= 1)
        # Hand-checked horizontal centers in the first 768x576 sample.
        for x, expected in zip(
            sorted((p["bbox"][0] + p["bbox"][2]) / 2 for p in people), [268, 515, 662]
        ):
            self.assertAlmostEqual(x, expected, delta=12)

    def test_consecutive_frames_and_entry(self):
        tracker = Tracker(2.5)

        def ids(index):
            detections = self.detector.detect(self.frames[index])
            tracker.update(detections, index / 10, self.frames[index])
            return [
                p["track_id"] for p in sorted(detections, key=lambda p: p["bbox"][0])
            ]

        first = ids(0)
        self.assertEqual(ids(5), first)
        later = ids(10)
        self.assertEqual(later[:3], first)
        self.assertEqual(len(later), 4)
        self.assertNotIn(later[3], first)

    def test_exit_short_disappearance_and_expiry(self):
        tracker = Tracker(2.5)
        person = self.frames[0][90:400, 375:600]
        empty = self.frames[0][340:, :]

        def observe(image, when):
            people = self.detector.detect(image)
            tracker.update(people, when, image)
            return [p["track_id"] for p in people]

        self.assertEqual(observe(person, 0), [1])
        self.assertEqual(observe(empty, 0.5), [])
        self.assertEqual(observe(person, 1), [1])
        self.assertEqual(observe(empty, 4), [])
        self.assertFalse(tracker.active)
        self.assertEqual(observe(person, 5), [2])

    def extract(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "walk.mp4"
            writer = cv2.VideoWriter(
                str(clip), cv2.VideoWriter_fourcc(*"mp4v"), 10, (768, 576)
            )
            self.assertTrue(writer.isOpened())
            for frame in self.frames:
                writer.write(frame)
            writer.release()
            res = self.client.post(
                "/api/videos?sample_fps=2",
                files={"file": ("walk.mp4", clip.read_bytes(), "video/mp4")},
            )
        self.assertEqual(res.status_code, 202, res.text)
        return "/api/videos/" + res.json()["id"]

    def test_api_results_timestamps_download_and_cleanup(self):
        path = self.extract()
        original = self.client.get(path).json()
        raw = self.client.get(path + "/frames/0").content
        annotated = path + "/frames/0?annotated=true"
        self.assertEqual(self.client.get(annotated).status_code, 404)
        self.assertEqual(self.client.post(path + "/detections").status_code, 202)
        job = self.client.get(path).json()
        result = job.pop("detection")
        self.assertEqual(job, original)
        self.assertEqual(result["status"], "complete", result)
        self.assertEqual(result["processed"], 3)
        self.assertEqual(len(result["frames"]), job["extracted_count"])
        for source, record in zip(job["frames"], result["frames"]):
            for key, value in source.items():
                self.assertEqual(record[key], value)
            self.assertEqual(record["people_count"], len(record["people"]))
            self.assertGreaterEqual(record["people_count"], 3)
            self.assertEqual(
                len({p["track_id"] for p in record["people"]}), record["people_count"]
            )
        saved = next(storage.ROOT.glob("*/detection/metadata.json"))
        self.assertEqual(json.loads(saved.read_text()), result)
        photo = self.client.get(annotated + "&download=true")
        self.assertEqual(photo.status_code, 200)
        self.assertIn("annotated-frame-1.jpg", photo.headers["content-disposition"])
        self.assertNotEqual(photo.content, raw)
        self.assertEqual(self.client.get(path + "/frames/0").content, raw)
        self.assertEqual(self.client.post(path + "/detections").status_code, 409)
        self.assertEqual(self.client.delete(path).status_code, 204)
        self.assertFalse(saved.exists())
        self.assertEqual(self.client.get(annotated).status_code, 404)

    def test_invalid_requests_and_recovery(self):
        self.assertEqual(
            self.client.post("/api/videos/not-a-job/detections").status_code, 422
        )
        self.assertEqual(
            self.client.post("/api/videos/" + "a" * 32 + "/detections").status_code, 404
        )
        job = storage.create_job()
        path = "/api/videos/" + job.name[4:]
        storage.publish(job, status="processing")
        self.assertEqual(self.client.post(path + "/detections").status_code, 409)
        storage.publish(job, status="complete")
        (job / "detection").mkdir()
        storage.publish(job / "detection", status="processing")
        self.assertEqual(self.client.delete(path).status_code, 409)
        storage.sweep(recover=True)
        self.assertEqual(storage.detection(job)["status"], "failed")

    def test_missing_model_retry_and_unreadable_frame(self):
        path = self.extract()
        with patch.dict(
            os.environ, PERSON_MODEL_PATH=str(storage.ROOT / "missing.onnx")
        ):
            self.assertEqual(self.client.post(path + "/detections").status_code, 202)
        result = self.client.get(path).json()
        self.assertEqual(result["status"], "complete")
        self.assertIn("missing", result["detection"]["error"])
        self.assertEqual(self.client.get(path + "/frames/0").status_code, 200)
        next(storage.ROOT.glob("*/frames/1.jpg")).write_bytes(b"broken")
        self.assertEqual(self.client.post(path + "/detections").status_code, 202)
        self.assertIn("Cannot read", self.client.get(path).json()["detection"]["error"])
        self.assertFalse(list(storage.ROOT.glob("*/detection/frames/*")))

    def test_invalid_settings(self):
        for key, value in [
            ("PERSON_MODEL_SHA256", "wrong"),
            ("PERSON_CONFIDENCE", "nan"),
            ("PERSON_NMS_IOU", "2"),
        ]:
            with (
                patch.dict(os.environ, {key: value}),
                self.assertRaises(DetectionError),
            ):
                PersonDetector()

    def test_sample_crossing_and_left_edge_exit(self):
        video = cv2.VideoCapture(str(SAMPLE))
        self.addCleanup(video.release)
        tracker = Tracker(2.5)
        observations = {}
        for index in range(176):
            ok, image = video.read()
            self.assertTrue(ok)
            if index % 5:
                continue
            people = self.detector.detect(image)
            tracker.update(people, index / 10, image)
            observations[index] = sorted(people, key=lambda p: p["bbox"][0])
        # The original center pedestrian passes behind the sign, then stands
        # on the left of the group. The rightmost walker rejoins on the right.
        left, center, right = [p["track_id"] for p in observations[0]]
        self.assertEqual(
            [p["track_id"] for p in observations[40][:3]], [center, left, right]
        )
        self.assertEqual(
            [p["track_id"] for p in observations[45][:3]], [center, left, right]
        )
        departing = observations[160][0]["track_id"]
        for index in [165, 170]:
            self.assertEqual(observations[index][0]["track_id"], departing)
        self.assertNotIn(departing, [p["track_id"] for p in observations[175]])
