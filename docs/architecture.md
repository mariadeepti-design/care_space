# Architecture and boundaries

## Current runtime

The browser loads the React single-page app. React Router selects a page, the shared shell owns temporary event history, and Dashboard checks FastAPI on mount and on manual refresh. The five-second timeout, failed requests and unexpected health payloads produce an unavailable state. The health response describes HTTP service liveness only.

Media remains separate from this request path. Video Analysis uses a temporary object URL. Live Monitoring requests only a camera track after user action. Closing the preview or leaving its route revokes the URL or stops the tracks. Person detection runs only on extracted frames after an explicit request. There is no patient identity store, alert queue or training worker.

## Video API

The API runs as one process with a single processing slot. Use a dedicated output volume per instance. Upload and extraction hold the slot together. Detection acquires it separately. A concurrent upload returns HTTP 429. This design does not support replicas sharing storage.

| Method and path | Purpose |
| --- | --- |
| GET /api/videos/limits | File, sample and retention limits for the UI |
| POST /api/videos?sample_fps=1 | Send one multipart file named `file` with a known Content-Length. Accepts supported MP4 and QuickTime MOV containers. Returns HTTP 202 with an opaque `id` after initial validation. |
| GET /api/videos/{id} | Poll for `processing`, `complete` or `failed`. Processing progress is based on decoded time when duration is known. |
| GET /api/videos/{id}/frames/{index} | JPEG from the zero-based sample list. Append `?download=true` for an attachment. |
| DELETE /api/videos/{id} | Delete finished or failed results. Active jobs return HTTP 409. |

Example using a non-sensitive clip and the returned ID

```sh
API=http://127.0.0.1:8000/api/videos
curl -fsS -F 'file=@sample.mp4;type=video/mp4' "$API?sample_fps=2"
ID=replace_with_returned_id
curl -fsS "$API/$ID"
# After status becomes complete
curl -fsS "$API/$ID/frames/0?download=true" -o first-frame.jpg
curl -fsS -X DELETE "$API/$ID"
```

FastAPI checks request size before multipart parsing and file size afterward. It validates the suffix, MIME, initial container atom and common file brands and generates filenames independently of client input. Empty, oversized and unsupported uploads receive 400, 413 and 415 respectively. Unknown upload lengths receive 411. The API rejects rates outside 0.1–10. A 202 response does not guarantee the clip is readable.

A background task runs a separate time-limited Python process with an additional 2 GiB virtual address limit on Linux. PyAV forces the MOV demuxer with external data references disabled. The first non-cover video track is decoded in presentation order. OpenCV handles quarter-turn rotations and JPEG encoding. Reported resolution is the encoded raster before rotation. Average FPS divides presented frame count by video duration. The frame sequence uses zero-based `source_index` in JSON and one-based labels in the UI. Exact seconds equal `pts × time_base`. The server rejects missing or decreasing timestamps instead of inventing them.

### Storage and cleanup

Each `VIDEO_OUTPUT_DIR/job-<id>/` contains a marker, atomically replaced `metadata.json` and `frames/0.jpg`, `frames/1.jpg` and so on. The worker never serves the temporary original. The API deletes it after success or failure and removes partial frames on failure. Startup recovers interrupted jobs as failed. The server sweeps marked expired directories at startup, every five minutes and on upload. If stopped, cleanup resumes on startup. Manual deletion is available for finished jobs. No listing endpoint exposes other jobs.

Use an access-controlled gateway and restrict storage and log access. CORS does not authenticate requests. A worker subprocess limits resource consumption but does not provide a security sandbox. Hostile uploads require isolation, patch management and rate limiting. For future horizontal scaling, move work to a durable queue and shared authorized artifact storage before enabling replicas.

## Human detection and tracking

The FastAPI video router accepts an on-demand detection request for a finished job. A CPU subprocess checks the configured model digest and creates one ONNX Runtime session for the whole sequence. The default is [YOLOX-Tiny](https://github.com/Megvii-BaseDetection/YOLOX) pretrained on COCO. The model receives top-left letterboxed BGR inputs with no normalization. The detector decodes stride 8, 16 and 32 predictions, filters on class zero and confidence, clips boxes to the original JPEG, then applies non-maximum suppression. Detection IDs start at one in each frame.

The separate tracker uses SciPy linear assignment with a cost combining predicted box overlap, center and bottom-edge movement, size changes, time since last observation and coarse color medians from two clothing bands. Those colors stay in memory only. Motion extrapolation stops after 1.5 seconds. Geometric gates and unmatched assignment options prevent forcing every new detection onto an old track. Unmatched tracks generate no boxes and expire using source time. The algorithm uses no face matching or cross-video identifier. Track numbers restart with each job and colors may repeat.

A worker publishes progress and final JSON atomically under the detection subdirectory. A job-level lock protects processing transitions against deletion and expiry. Expiration skips active detection jobs and startup marks interrupted work failed. A failed detection clears partial annotations. Original frames and their metadata remain unchanged. The parent directory owns both outputs and their retention period. See the [API table](../README.md#human-detection-api).

## Planned pipeline

| Boundary | Future responsibility |
| --- | --- |
| ml/pipeline/pose_estimation | Extract keypoints with visibility and confidence information |
| ml/pipeline/activity_recognition | Classify temporal windows per track and handle insufficient evidence |
| ml/pipeline/fall_detection | Identify possible falls with validated temporal rules and an uncertainty policy |

Keep compute-intensive jobs outside the web request loop. Version the inputs, model artifacts and event schema before adding workers. A track ID cannot establish patient identity. Define secure enrollment, patient-to-caregiver permissions, audit logging, retention and deletion before handling real care data.

## Training and evaluation

Keep training and evaluation offline in ml/training and ml/evaluation. Reserve ml/datasets for future adapters or manifests and ml/models for ignored local artifacts. Keep raw data and weights outside Git. Review labels, consent and the actual dataset organization before choosing loaders. Split by participant or recording group to prevent leakage. Plan per-class activity evaluation, missed falls, false alarms per observation hour and time to alert. Only publish results from reproducible held-out evaluations.
