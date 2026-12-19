"""Explicit, checksum-pinned provisioning. Inference never makes network calls."""

import argparse
import hashlib
import urllib.request
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[3]
MODEL = ROOT / ".models/yolox_tiny.onnx"
MODEL_URL = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_tiny.onnx"
MODEL_HASH = "427cc366d34e27ff7a03e2899b5e3671425c262ea2291f88bb942bc1cc70b0f7"
SAMPLE = ROOT / ".fixtures/vtest.avi"
SAMPLE_URL = (
    "https://raw.githubusercontent.com/opencv/opencv/4.12.0/samples/data/vtest.avi"
)
SAMPLE_HASH = "45cddc9490be69345cbdab64ca583be65987e864ca408038e648db99e10516cf"


def fetch(path, url, digest):
    if path.exists():
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(
                f"Checksum mismatch for {path}. Existing file left untouched."
            )
    else:
        path.parent.mkdir(exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            temp = Path(tmp.name)
        try:
            with urllib.request.urlopen(url, timeout=90) as response:
                data = response.read(25_000_000)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Checksum mismatch downloading {path.name}")
            temp.write_bytes(data)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    print(f"Verified {path.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--test-video",
        action="store_true",
        help="Also fetch the OpenCV pedestrian test clip",
    )
    args = parser.parse_args()
    fetch(MODEL, MODEL_URL, MODEL_HASH)
    if args.test_video:
        fetch(SAMPLE, SAMPLE_URL, SAMPLE_HASH)
