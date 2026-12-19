"""One model session and one fresh tracker for an entire extraction job."""

import json
import sys
from pathlib import Path

import cv2

from app.services.tracking.tracker import Tracker
from app.services.video_upload import storage

from .assets import MODEL_HASH
from .detector import DetectionError, PersonDetector, setting

COLORS = [
    (104, 226, 57),
    (0, 197, 255),
    (255, 216, 64),
    (222, 135, 255),
    (114, 132, 255),
    (250, 170, 171),
]


def annotate(image, people):
    height, width = image.shape[:2]
    scale = max(0.4, min(width, height) / 1100)
    line = max(2, round(scale * 4))
    labels = []
    for person in people:
        track_id = person["track_id"]
        color = COLORS[(track_id - 1) % len(COLORS)]
        x, y, right, bottom = person["bbox"]
        cv2.rectangle(image, (x, y), (right - 1, bottom - 1), color, line)
        label = f"T{track_id}  {person['confidence']:.0%}"
        (w, h), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
        left = max(0, min(x, width - w - 10))
        label_height = h + baseline + 8
        top = max(0, y - label_height)
        # Prefer above the box. Move a label below or up a row in crowds.
        for candidate in (y - label_height, bottom, y - 2 * label_height, y):
            if 0 <= candidate <= height - label_height and all(
                left + w + 10 < l
                or left > r
                or candidate + label_height < t
                or candidate > b
                for l, t, r, b in labels
            ):
                top = candidate
                break
        labels.append((left, top, left + w + 10, top + label_height))
        cv2.rectangle(
            image, (left, top), (left + w + 10, top + h + baseline + 8), color, -1
        )
        cv2.putText(
            image,
            label,
            (left + 5, top + h + 4),
            cv2.FONT_HERSHEY_SIMPLEX,
            scale,
            (35, 25, 12),
            1,
            cv2.LINE_AA,
        )


def run(job: Path):
    output = job / "detection"
    metadata = json.loads((job / "metadata.json").read_text())
    detector = PersonDetector()
    tracker = Tracker(setting("TRACK_MAX_GAP_SECONDS", 2.5, 60))
    frames = metadata["frames"]
    (output / "frames").mkdir()
    results = []
    written = 0
    for index, frame in enumerate(frames):
        image = cv2.imread(str(job / "frames" / f"{index}.jpg"))
        if image is None:
            raise DetectionError(
                f"Cannot read sample {index + 1}. Extract the video again."
            )
        people = detector.detect(image)
        tracker.update(people, frame["timestamp_seconds"], image)
        results.append({**frame, "people_count": len(people), "people": people})
        annotate(image, people)
        ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if not ok:
            raise DetectionError("Could not encode annotated frame.")
        written += jpeg.nbytes
        if written > 150 * 1024**2:
            raise DetectionError(
                "Annotation output exceeds 150 MiB. Extract fewer samples."
            )
        (output / "frames" / f"{index}.jpg").write_bytes(jpeg.tobytes())
        storage.publish(
            output,
            status="processing",
            processed=index + 1,
            progress=(index + 1) * 100 // len(frames),
        )
    storage.publish(
        output,
        status="complete",
        progress=100,
        processed=len(frames),
        model="YOLOX-Tiny COCO" if detector.digest == MODEL_HASH else "YOLOX COCO",
        model_sha256=detector.digest,
        confidence_threshold=detector.confidence,
        nms_iou=detector.nms,
        max_gap_seconds=tracker.max_gap,
        frames=results,
    )


if __name__ == "__main__":
    cv2.setNumThreads(1)
    directory = Path(sys.argv[1])
    try:
        run(directory)
    except DetectionError as exc:
        storage.fail(directory / "detection", str(exc))
