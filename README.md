# CareSpace

CareSpace is a Human Activity Recognition and Fall Detection System in early development. Milestone 3 adds on-demand person detection and job-local tracking to the video frame gallery. The application starts without weights. Human Detection needs the pretrained model described below. No training data or Google Drive access is required.

**Development preview only.** CareSpace cannot detect falls, notify a caregiver or provide emergency assistance. Use non-sensitive test media. The patient and caregiver pages illustrate separate workflows without access controls.

![CareSpace annotated pedestrian sample](docs/human-detection.png)

[Enlarged frame preview](docs/frame-preview.png) · [Windows PowerShell setup](#windows-powershell-setup) · [Detection API](#human-detection-api)

These browser screenshots use the [OpenCV pedestrian sample](https://github.com/opencv/opencv/blob/4.12.0/samples/data/vtest.avi). Weights, the sample video and individual output frames stay outside Git.

## Explore the workspace

| Page | Route | Current functionality |
| --- | --- | --- |
| Dashboard | `/` | API health check, shortcuts, recent preview events |
| Video Analysis | `/video` | MP4 and MOV upload, local preview, sampling controls, person detection, track IDs, original and annotated JPEGs. WebM preview remains local. |
| Live Monitoring | `/live` | Opt-in camera preview without audio, with stream cleanup on exit |
| Patient Portal | `/patient` | Personal messages and activity history layouts |
| Caregiver Portal | `/caregiver` | Possible fall alerts, timestamps, disabled acknowledgement, messages and history |
| Model Training | `/training` | External dataset information and empty training run panel |
| Reports and History | `/reports` | Current tab's preview events and placeholders for reports and alerts |

Local video and camera previews stay in your browser. Only **Upload & extract** sends a clip to the API. A timestamp and a generic preview label are kept in React state for the latest 100 events. Reloading clears them. Only the Video Analysis page runs person detection. The camera preview stays local. No pose estimation, activity recognition or fall detection runs.

## Architecture

| Directory | Responsibility |
| --- | --- |
| [frontend](frontend) | React, React Router, Vite, CSS, Lucide icons, locally bundled Manrope, Playwright |
| [backend](backend) | Python, FastAPI, Uvicorn, dotenv, explicit CORS origins, multipart uploads, PyAV, headless OpenCV, ONNX Runtime and SciPy |
| [ml](ml) | Optional path configuration, empty dataset and model locations, planned training, evaluation and inference modules |
| [docs](docs) | [Architecture](docs/architecture.md) and [development and training guide](docs/development.md) |

## Local development

Use Node.js 24 with npm and Python 3.12 with venv. The examples use a POSIX shell. Clone once and open two terminals in the repository root.

```sh
git clone https://github.com/mariadeepti-design/care_space.git
cd care_space
```

### Terminal 1 · API

```sh
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m app.services.human_detection.assets --test-video
.venv/bin/uvicorn app.main:app --reload
```

Check [API documentation](http://127.0.0.1:8000/docs) or run `curl -fsS http://127.0.0.1:8000/health`. Expect HTTP 200 and `{"service":"carespace","status":"ok"}`.

### Terminal 2 · Dashboard

```sh
cd frontend
npm ci
npm run dev -- --strictPort
```

Visit [the dashboard](http://localhost:5173). Check that **Backend API** says **Connected**. Try Open video with a short non-sensitive clip, close it, then open Reports and History. Camera access requires localhost or HTTPS and browser permission.

### Windows PowerShell setup

Use 64-bit Python 3.12 with the Python launcher, Node.js 24, Git and the Microsoft Visual C++ x64 runtime. Tests need FFmpeg with libx264 and ffprobe on PATH. Install missing tools with WinGet and reopen PowerShell after installation.

```powershell
winget install --id Git.Git --exact
winget install --id Python.Python.3.12 --exact
winget install --id OpenJS.NodeJS.LTS --exact
winget install --id Microsoft.VCRedist.2015+.x64 --exact
winget install --id Gyan.FFmpeg --exact
```

Terminal 1, starting in a parent folder of your choice. For an existing checkout, skip the clone and start inside care_space instead.

```powershell
git clone https://github.com/mariadeepti-design/care_space.git
Set-Location .\care_space
Set-Location .\backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m app.services.human_detection.assets --test-video
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2, starting in the repository root. The optional FFmpeg command converts three seconds of the public test video to an MP4 under your temporary directory. Use a new filename if that file already exists.

```powershell
ffmpeg -n -i .\backend\.fixtures\vtest.avi -t 3 -c:v libx264 -pix_fmt yuv420p -crf 16 "$env:TEMP\carespace-people.mp4"
Set-Location .\frontend
npm.cmd ci
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd test
npm.cmd run dev -- --strictPort
```

The Python commands use the virtual environment directly. There is no need to change PowerShell script execution policy. For routine restarts run just the final server command in each directory.

### Extract frames

1. Open [Video Analysis](http://localhost:5173/video). Select or drop a non-sensitive MP4 or MOV. Playback depends on browser codecs. Even when the browser cannot play the clip, the backend can attempt extraction.
2. Choose **Samples per second** from 0.1 to 10. The default is 1. Select **Upload & extract** and keep the tab open during transfer. The page shows upload and decoding progress.
3. Check the duration, average source FPS, encoded resolution, total decoded frames and extracted count. Select a thumbnail for a larger view. Use the arrow keys to move between frames and Escape to close. Download individual JPEGs using the download icons.
4. Select **Human Detection**. The original frames remain available while the worker runs. Start with 2–5 samples per second for a short moving scene. With the Windows example, choose `%TEMP%\carespace-people.mp4` in the file dialog and sample at 2 fps.
5. Use **Original** and **Annotated** to switch both the gallery and the viewer. Download saves the selected version. **D1** is detection 1 in one frame. **T1** is track 1 within this job. D numbers can change with confidence ordering. A track ID is a tentative association, never a patient identity. Empty frames show zero people.
6. Use **Delete results** to remove the current server job. Refreshing this tab restores its current job via session storage. **Choose another video** forgets the current job ID in the UI and leaves its results on disk until expiry.

Sampling starts at the first presented frame. For each target interval the worker selects the first actual frame at or after the target. It skips gaps and never duplicates a frame to reach a higher sampling rate. Displayed seconds are rounded to milliseconds. The exact source presentation timestamp (PTS) and rational time base are available in the viewer and metadata, including nonzero start offsets.

**Limits** include one active job, ten retained jobs, 10 minutes, 36,000 source frames, 8,294,400 pixels per frame, 4,096 pixels per side, 300 extracted frames and 150 MiB of JPEGs per job. Upload and worker each have a 120-second timeout. Reduce the sampling rate or trim the clip if a limit is exceeded. See [API usage and storage](docs/architecture.md#video-api).

### Human Detection API

Provision the [official YOLOX-Tiny COCO ONNX release](https://github.com/Megvii-BaseDetection/YOLOX/releases/tag/0.1.1rc0) from `backend/` with `python -m app.services.human_detection.assets`. The downloader validates SHA-256 before installing. Add `--test-video` for automated tests. The default model uses a 416 × 416 input. The worker loads it once per job, performs CPU inference on every extracted JPEG, retains only COCO person proposals, suppresses overlapping boxes and assigns track IDs in timestamp order. See [implementation notes](docs/architecture.md#human-detection-and-tracking).

| Request | Result |
| --- | --- |
| POST `/api/videos/{id}/detections` | Start detection for a completed extraction, no body. Returns 202. Concurrent processing returns 429. Unfinished extraction or duplicate detection returns 409. |
| GET `/api/videos/{id}` | Existing extraction metadata plus a `detection` object after starting. Poll until `status` inside that object becomes `complete` or `failed`. Progress includes `processed` and percentage `progress`. |
| GET `/api/videos/{id}/frames/{index}?annotated=true` | Zero-based annotated JPEG. Append `&download=true` to download. Omit `annotated` for the original. |
| DELETE `/api/videos/{id}` | Remove both sets of frames and metadata after processing. |

Results reside in `job-<id>/detection/metadata.json` and `job-<id>/detection/frames/`. Each result preserves source index, PTS, time base and seconds. Each person carries `detection_id`, `track_id`, `confidence` and an `[x1,y1,x2,y2]` box in original extracted JPEG pixels, with exclusive right and bottom bounds. Confidence is objectness multiplied by the person score. It is not a clinical probability. Detection has a separate 300-second timeout and 150 MiB JPEG limit. A failed run leaves the original extraction available for retry.

### Configuration

Defaults work without any environment files. For overrides, copy the relevant example to a new ignored `.env` in the same directory. Restart the affected service after changes.

| Example | Variable | Use |
| --- | --- | --- |
| [frontend](frontend/.env.example) | `VITE_API_URL` | Public API base URL without /health. When unset, Vite dev proxies /health and /api to port 8000. A production build shows Not configured until rebuilt with the URL. |
| [backend](backend/.env.example) | `CORS_ORIGINS` | Comma-separated exact frontend origins, including scheme and port, with no trailing slash. Defaults cover localhost and 127.0.0.1 on 5173. |
| [backend](backend/.env.example) | `VIDEO_OUTPUT_DIR` | Dedicated private directory, default `uploads` relative to the backend working directory. Keep custom storage outside the checkout. |
| [backend](backend/.env.example) | `MAX_UPLOAD_MB` | Maximum file size in MiB, default 100. |
| [backend](backend/.env.example) | `VIDEO_RETENTION_HOURS` | Positive integer, default 24. Expiration starts at job creation. |
| backend | `PERSON_MODEL_PATH` | Defaults to `.models/yolox_tiny.onnx`. Use only trusted, compatible raw-head YOLOX COCO ONNX exports. |
| backend | `PERSON_MODEL_SHA256` | Expected model digest. The official default is pinned in the downloader and .env.example. |
| backend | `PERSON_CONFIDENCE` | Minimum person confidence, default 0.50, greater than zero and at most 1. |
| backend | `PERSON_NMS_IOU` | Overlap suppression threshold, default 0.45, greater than zero and at most 1. |
| backend | `TRACK_MAX_GAP_SECONDS` | How long an unmatched track remains eligible, default 2.5, greater than zero and at most 60. |
| [ml](ml/.env.example) | `CARESPACE_DATASET_DIR` | Training process only. Leave unset now. See [Drive instructions](docs/development.md#connect-the-dataset-during-training). |

Never put credentials or private data in Vite variables. They are visible to the browser.

## Verify

For tests, install FFmpeg with libx264 and ffprobe on PATH (e.g. `sudo apt install ffmpeg` on Ubuntu). They generate test clips and verify timestamps. The runtime uses PyAV wheels and does not invoke the FFmpeg CLI. Run from the repository root with the API running for browser tests. Python tests use an in-process API and temporary storage.

```sh
(cd backend && .venv/bin/python -m unittest discover -s tests -v)
cd frontend
npm run build
npx playwright install chromium
npm test
```

If Chromium is already installed, skip the browser download and use `CHROMIUM_PATH=/usr/bin/chromium npm test` with its actual path. Playwright starts or reuses Vite on 5173. It uses a simulated camera device and checks connectivity, navigation, stream shutdown, history reset, validation, extraction, real model inference, annotated downloads and deletion. See [manual checks](docs/development.md#manual-checks).

## Deploy independently

1. Deploy `backend/` on a Python host with HTTPS. Use Python 3.12, install with `pip install -r requirements.txt`, provision the model with `python -m app.services.human_detection.assets` at build time, and start with `uvicorn app.main:app --host 0.0.0.0 --port "$PORT"` where the host supplies PORT. Configure the health probe at `/health`. Use one instance with one Uvicorn worker, a private writable volume, subprocess support and enough temporary disk space for multipart uploads. Configure the gateway to preserve Content-Length and limit request size to the file limit plus 64 KiB. Protect the API behind access controls and rate limits before exposing it to other users.
2. Import the GitHub repository into Vercel. Choose `main`, root directory `frontend`, Vite preset, Node 24, install command `npm ci`, build command `npm run build` and output directory `dist`. Set `VITE_API_URL` to the HTTPS API origin for the intended environment. Deploy or rebuild after changing it.
3. Set the API's `CORS_ORIGINS` to the actual frontend origin, for example `https://your-project.vercel.app`. Add approved preview origins individually if needed and restart the API. Do not use a wildcard.
4. Check the deployed dashboard's API status. Reload `/patient` directly to verify the SPA rewrite in [vercel.json](frontend/vercel.json). Test camera permission on HTTPS with a test device.

Neither service needs Google Drive. Vercel serves only the frontend. Production patient use requires privacy, security and clinical validation beyond this milestone.

## Review boundary

Milestone 3 ends at person detection and tracking. Short gaps can be bridged, but missed detections, occlusion, crossings, similar clothing, fast motion and sparse sampling can cause incorrect counts, ID swaps or new IDs. Intervals longer than the configured gap force new tracks. Validation uses a limited public sample and cannot establish real-world tracking reliability.

The API has no account or per-job authorization. Anyone with the opaque job ID can retrieve or delete its results. Keep it in a trusted test environment, restrict access logs and avoid patient media. There is no live person tracking, identity recognition, activity classification or alerting.
