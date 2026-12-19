"""Decode in a separate process and sample the original presentation timeline."""

import sys
from fractions import Fraction
from pathlib import Path

import av
import cv2

from app.services.video_upload.storage import MAX_SAMPLES, fail, publish

MAX_SECONDS = 600
MAX_PIXELS = 3840 * 2160
MAX_FRAMES = 36000
MAX_OUTPUT_BYTES = 150 * 1024**2


class InvalidVideo(Exception):
    pass


def encode(frame, path):
    image = frame.to_ndarray(format="bgr24")
    rotations = {
        90: cv2.ROTATE_90_COUNTERCLOCKWISE,
        180: cv2.ROTATE_180,
        270: cv2.ROTATE_90_CLOCKWISE,
    }
    angle = frame.rotation % 360
    if angle in rotations:
        image = cv2.rotate(image, rotations[angle])
    ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise OSError("JPEG encoding failed")
    return path.write_bytes(jpeg.tobytes())


def extract(job: Path, rate: Fraction):
    frames = job / "frames"
    frames.mkdir()
    samples = []
    written = 0
    # Force the MOV/MP4 demuxer and prevent external data references.
    with (
        (job / "source").open("rb") as source,
        av.open(
            source,
            format="mov",
            options={
                "enable_drefs": "0",
                "use_absolute_path": "0",
                "protocol_whitelist": "file",
            },
        ) as container,
    ):
        streams = [
            s
            for s in container.streams.video
            if not av.stream.Disposition.attached_pic & s.disposition
        ]
        if not streams:
            raise InvalidVideo("No video track found. Choose an MP4 or MOV with video.")
        stream = streams[0]
        stream.codec_context.thread_count = 2
        stream.codec_context.options = {"err_detect": "explode"}
        width, height = stream.codec_context.width, stream.codec_context.height
        if not 0 < width * height <= MAX_PIXELS or max(width, height) > 4096:
            raise InvalidVideo("Unsupported dimensions. Use a video up to 3840 × 2160.")
        estimate = stream.duration * stream.time_base if stream.duration else None
        if (estimate and estimate > MAX_SECONDS) or stream.frames > MAX_FRAMES:
            raise InvalidVideo("Use a clip up to 10 minutes and 36,000 source frames.")

        first = previous = None
        next_sample = Fraction(0)
        last_percent = 0
        for index, frame in enumerate(container.decode(stream)):
            if frame.pts is None or frame.time_base is None:
                raise InvalidVideo("The video is missing presentation timestamps.")
            if frame.is_corrupt or (frame.width, frame.height) != (width, height):
                raise InvalidVideo("Corrupt frame or changing video dimensions.")
            timestamp = frame.pts * frame.time_base
            if first is None:
                first = timestamp
            if previous is not None and timestamp < previous:
                raise InvalidVideo("Invalid presentation timestamp order.")
            elapsed = timestamp - first
            if elapsed > MAX_SECONDS or index >= MAX_FRAMES:
                raise InvalidVideo("Video exceeds the duration or frame limit.")

            # Take the first actual frame at or after each target. Skip gaps,
            # never repeat a frame, and retain absolute PTS including start offsets.
            if elapsed >= next_sample:
                if len(samples) >= MAX_SAMPLES:
                    raise InvalidVideo(
                        "Over 300 samples. Reduce the rate or trim the clip."
                    )
                written += encode(frame, frames / f"{len(samples)}.jpg")
                if written > MAX_OUTPUT_BYTES:
                    raise InvalidVideo(
                        "Output exceeds 150 MiB. Reduce the sampling rate."
                    )
                samples.append(
                    {
                        "source_index": index,
                        "pts": frame.pts,
                        "time_base": str(frame.time_base),
                        "timestamp_seconds": float(timestamp),
                    }
                )
                next_sample = (elapsed * rate // 1 + 1) / rate
            if estimate and estimate > 0:
                percent = min(99, int(100 * elapsed / estimate))
                if percent >= last_percent + 2:
                    publish(job, status="processing", progress=percent)
                    last_percent = percent
            previous = timestamp

        # QuickTime edit lists may exclude frames counted in the container header.
        # Validate the decoded presentation interval, not the packet count.
        if not samples:
            raise InvalidVideo(
                "Incomplete or unreadable video. Try exporting the clip again."
            )
        duration = (
            elapsed + frame.duration * frame.time_base if frame.duration else estimate
        )
        if estimate and duration and duration + Fraction(1, 20) < estimate:
            raise InvalidVideo("The video ends early. Try exporting the clip again.")
        if not duration or duration <= 0 or duration > MAX_SECONDS:
            raise InvalidVideo("Invalid duration or clip exceeds ten minutes.")
        publish(
            job,
            status="complete",
            progress=100,
            duration_seconds=float(duration),
            fps=float((index + 1) / duration),
            width=width,
            height=height,
            total_frames=index + 1,
            sample_fps=float(rate),
            extracted_count=len(samples),
            frames=samples,
        )


if __name__ == "__main__":
    if sys.platform.startswith("linux"):
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    cv2.setNumThreads(1)
    directory = Path(sys.argv[1])
    try:
        extract(directory, Fraction(sys.argv[2]))
    except InvalidVideo as error:
        fail(directory, str(error))
    except av.FFmpegError:
        fail(directory, "Unreadable video or unsupported codec. Try an H.264 MP4.")
