"""COCO YOLOX ONNX with raw detection heads and top-left letterboxing."""

import hashlib
import os
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

from .assets import MODEL, MODEL_HASH

ort.disable_telemetry_events()


class DetectionError(Exception):
    """Safe to present to a user."""


def setting(key, default, maximum=1):
    try:
        value = float(os.getenv(key, default))
        if 0 < value <= maximum:
            return value
    except ValueError:
        pass
    raise DetectionError(f"Check {key} in the API environment.")


class PersonDetector:
    def __init__(self):
        self.confidence = setting("PERSON_CONFIDENCE", 0.50)
        self.nms = setting("PERSON_NMS_IOU", 0.45)
        path = Path(os.getenv("PERSON_MODEL_PATH", MODEL))
        if not path.is_file():
            raise DetectionError(
                "Person model missing. Run python -m app.services.human_detection.assets in backend."
            )
        data = path.read_bytes()
        self.digest = hashlib.sha256(data).hexdigest()
        if self.digest != os.getenv("PERSON_MODEL_SHA256", MODEL_HASH).lower():
            raise DetectionError(
                "Model checksum mismatch. Check the model path and SHA-256."
            )
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            data, options, providers=["CPUExecutionProvider"]
        )
        image = self.session.get_inputs()[0]
        self.input_name = image.name
        self.size = image.shape[-1]
        if (
            not isinstance(self.size, int)
            or image.shape != [1, 3, self.size, self.size]
            or self.size % 32
        ):
            raise DetectionError("Use a square, fixed-size YOLOX COCO ONNX model.")
        grids = []
        for stride in (8, 16, 32):
            side = self.size // stride
            y, x = np.indices((side, side))
            grids.append(
                np.column_stack((x.ravel(), y.ravel(), np.full(side * side, stride)))
            )
        self.grid = np.concatenate(grids).astype(np.float32)
        if self.session.get_outputs()[0].shape != [1, len(self.grid), 85]:
            raise DetectionError("Expected raw YOLOX heads with 80 COCO classes.")

    def detect(self, image):
        height, width = image.shape[:2]
        scale = min(self.size / height, self.size / width)
        h, w = max(1, int(height * scale)), max(1, int(width * scale))
        padded = np.full((self.size, self.size, 3), 114, dtype=np.uint8)
        padded[:h, :w] = cv2.resize(image, (w, h))
        tensor = np.ascontiguousarray(padded.transpose(2, 0, 1)[None], dtype=np.float32)
        pred = self.session.run(None, {self.input_name: tensor})[0][0]
        # COCO person is class zero. Exclude proposals whose best class is different.
        scores = pred[:, 4] * pred[:, 5]
        keep = (scores >= self.confidence) & (pred[:, 5:].argmax(axis=1) == 0)
        if not keep.any():
            return []
        grid = self.grid[keep]
        rows = pred[keep]
        centers = (rows[:, :2] + grid[:, :2]) * grid[:, 2:] / scale
        sizes = np.exp(rows[:, 2:4]) * grid[:, 2:] / scale
        boxes = np.column_stack((centers - sizes / 2, centers + sizes / 2))
        boxes = np.rint(np.clip(boxes, 0, [width, height, width, height])).astype(int)
        xywh = boxes.copy()
        xywh[:, 2:] -= boxes[:, :2]
        scores = scores[keep]
        picks = cv2.dnn.NMSBoxes(xywh.tolist(), scores.tolist(), 0.0, self.nms)
        people = []
        for idx in np.asarray(picks).ravel():
            if min(xywh[idx, 2:]) > 0:
                people.append(
                    {
                        "detection_id": len(people) + 1,
                        "bbox": boxes[idx].tolist(),
                        "confidence": float(scores[idx]),
                    }
                )
        return people
