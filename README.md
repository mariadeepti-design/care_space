# CareSpace

CareSpace is a Human Activity Recognition and Fall Detection System in early development. Milestone 2 adds explicit video uploads, timestamped frame extraction and a downloadable gallery to the React dashboard and FastAPI service. The application starts without model weights, training data, accounts or cloud credentials.

**Development preview only.** CareSpace cannot detect falls, notify a caregiver or provide emergency assistance. Use non-sensitive test media. The patient and caregiver pages illustrate separate workflows without access controls.

![CareSpace dashboard showing a connected API and inactive detection](docs/dashboard.png)

## Explore the workspace

| Page | Route | Current functionality |
| --- | --- | --- |
| Dashboard | `/` | API health check, shortcuts, recent preview events |
| Video Analysis | `/video` | MP4 and MOV upload, local preview, sampling controls, frame gallery and JPEG downloads. WebM preview remains local. |
| Live Monitoring | `/live` | Opt-in camera preview without audio, with stream cleanup on exit |
| Patient Portal | `/patient` | Personal messages and activity history layouts |
| Caregiver Portal | `/caregiver` | Possible fall alerts, timestamps, disabled acknowledgement, messages and history |
| Model Training | `/training` | External dataset information and empty training run panel |
| Reports and History | `/reports` | Current tab's preview events and placeholders for reports and alerts |

Local video and camera previews stay in your browser. Only **Upload & extract** sends a clip to the API. A timestamp and a generic preview label are kept in React state for the latest 100 events. Reloading clears them. The app does not generate predictions or training metrics.

## Architecture

| Directory | Responsibility |
| --- | --- |
| [frontend](frontend) | React, React Router, Vite, CSS, Lucide icons, locally bundled Manrope, Playwright |
| [backend](backend) | Python, FastAPI, Uvicorn, dotenv, explicit CORS origins, multipart uploads, PyAV and headless OpenCV |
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

### Extract frames

1. Open [Video Analysis](http://localhost:5173/video). Select or drop a non-sensitive MP4 or MOV. Playback depends on browser codecs. Even when the browser cannot play the clip, the backend can attempt extraction.
2. Choose **Samples per second** from 0.1 to 10. The default is 1. Select **Upload & extract** and keep the tab open during transfer. The page shows upload and decoding progress.
3. Check the duration, average source FPS, encoded resolution, total decoded frames and extracted count. Select a thumbnail for a larger view. Use the arrow keys to move between frames and Escape to close. Download individual JPEGs using the download icons.
4. Use **Delete results** to remove the current server job. Refreshing this tab restores its current job via session storage. **Choose another video** forgets the current job ID in the UI and leaves its results on disk until expiry.

Sampling starts at the first presented frame. For each target interval the worker selects the first actual frame at or after the target. It skips gaps and never duplicates a frame to reach a higher sampling rate. Displayed seconds are rounded to milliseconds. The exact source presentation timestamp (PTS) and rational time base are available in the viewer and metadata, including nonzero start offsets.

**Limits** include one active job, ten retained jobs, 10 minutes, 36,000 source frames, 8,294,400 pixels per frame, 4,096 pixels per side, 300 extracted frames and 150 MiB of JPEGs per job. Upload and worker each have a 120-second timeout. Reduce the sampling rate or trim the clip if a limit is exceeded. See [API usage and storage](docs/architecture.md#video-api).

### Configuration

Defaults work without any environment files. For overrides, copy the relevant example to a new ignored `.env` in the same directory. Restart the affected service after changes.

| Example | Variable | Use |
| --- | --- | --- |
| [frontend](frontend/.env.example) | `VITE_API_URL` | Public API base URL without /health. When unset, Vite dev proxies /health and /api to port 8000. A production build shows Not configured until rebuilt with the URL. |
| [backend](backend/.env.example) | `CORS_ORIGINS` | Comma-separated exact frontend origins, including scheme and port, with no trailing slash. Defaults cover localhost and 127.0.0.1 on 5173. |
| [backend](backend/.env.example) | `VIDEO_OUTPUT_DIR` | Dedicated private directory, default `uploads` relative to the backend working directory. Keep custom storage outside the checkout. |
| [backend](backend/.env.example) | `MAX_UPLOAD_MB` | Maximum file size in MiB, default 100. |
| [backend](backend/.env.example) | `VIDEO_RETENTION_HOURS` | Positive integer, default 24. Expiration starts at job creation. |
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

If Chromium is already installed, skip the browser download and use `CHROMIUM_PATH=/usr/bin/chromium npm test` with its actual path. Playwright starts or reuses Vite on 5173. It uses a simulated camera device and checks connectivity, navigation, stream shutdown, history reset, validation, extraction, downloads and deletion. See [manual checks](docs/development.md#manual-checks).

## Deploy independently

1. Deploy `backend/` on a Python host with HTTPS. Use Python 3.12, install with `pip install -r requirements.txt`, and start with `uvicorn app.main:app --host 0.0.0.0 --port "$PORT"` where the host supplies PORT. Configure the health probe at `/health`. Use one instance with one Uvicorn worker, a private writable volume, subprocess support and enough temporary disk space for multipart uploads. Configure the gateway to preserve Content-Length and limit request size to the file limit plus 64 KiB. Protect the API behind access controls and rate limits before exposing it to other users.
2. Import the GitHub repository into Vercel. Choose `main`, root directory `frontend`, Vite preset, Node 24, install command `npm ci`, build command `npm run build` and output directory `dist`. Set `VITE_API_URL` to the HTTPS API origin for the intended environment. Deploy or rebuild after changing it.
3. Set the API's `CORS_ORIGINS` to the actual frontend origin, for example `https://your-project.vercel.app`. Add approved preview origins individually if needed and restart the API. Do not use a wildcard.
4. Check the deployed dashboard's API status. Reload `/patient` directly to verify the SPA rewrite in [vercel.json](frontend/vercel.json). Test camera permission on HTTPS with a test device.

Neither service needs Google Drive. Vercel serves only the frontend. Production patient use requires privacy, security and clinical validation beyond this milestone.

## Review boundary

Milestone 2 ends at frame extraction. The API has no account or per-job authorization. Anyone with the opaque job ID can retrieve or delete its results. Keep it in a trusted test environment, restrict access logs and avoid patient media. Review this milestone before adding any inference.
