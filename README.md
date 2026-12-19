# CareSpace

CareSpace is a Human Activity Recognition and Fall Detection System in early development. Milestone 1 delivers a working React dashboard, browser-only media previews and a FastAPI health service. The application starts without model weights, training data, accounts or cloud credentials.

**Development preview only.** CareSpace cannot detect falls, notify a caregiver or provide emergency assistance. Use non-sensitive test media. The patient and caregiver pages illustrate separate workflows without access controls.

![CareSpace dashboard showing a connected API and inactive detection](docs/dashboard.png)

## Explore the workspace

| Page | Route | Current functionality |
| --- | --- | --- |
| Dashboard | `/` | API health check, shortcuts, recent preview events |
| Video Analysis | `/video` | Local MP4 or WebM playback using browser codecs |
| Live Monitoring | `/live` | Opt-in camera preview without audio, with stream cleanup on exit |
| Patient Portal | `/patient` | Personal messages and activity history layouts |
| Caregiver Portal | `/caregiver` | Possible fall alerts, timestamps, disabled acknowledgement, messages and history |
| Model Training | `/training` | External dataset information and empty training run panel |
| Reports and History | `/reports` | Current tab's preview events and placeholders for reports and alerts |

The only API request from the dashboard is a health check. Video stays in the browser. A timestamp and a generic preview label are kept in React state for the latest 100 events. Reloading clears them. The app does not generate predictions or training metrics.

## Architecture

| Directory | Responsibility |
| --- | --- |
| [frontend](frontend) | React, React Router, Vite, CSS, Lucide icons, locally bundled Manrope, Playwright |
| [backend](backend) | Python, FastAPI, Uvicorn, dotenv, explicit CORS origins, service boundaries |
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
.venv/bin/python -m pip install -r requirements.txt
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

### Configuration

Defaults work without any environment files. For overrides, copy the relevant example to a new ignored `.env` in the same directory. Restart the affected service after changes.

| Example | Variable | Use |
| --- | --- | --- |
| [frontend](frontend/.env.example) | `VITE_API_URL` | Public API base URL without /health. When unset, Vite dev proxies /health to port 8000. A production build shows Not configured until rebuilt with the URL. |
| [backend](backend/.env.example) | `CORS_ORIGINS` | Comma-separated exact frontend origins, including scheme and port, with no trailing slash. Defaults cover localhost and 127.0.0.1 on 5173. |
| [ml](ml/.env.example) | `CARESPACE_DATASET_DIR` | Training process only. Leave unset now. See [Drive instructions](docs/development.md#connect-the-dataset-during-training). |

Never put credentials or private data in Vite variables. They are visible to the browser.

## Verify

With the API running on default settings, use a third terminal from the repository root.

```sh
(cd backend && .venv/bin/python -m unittest discover -s tests -v)
cd frontend
npm run build
npx playwright install chromium
npm test
```

If Chromium is already installed, skip the browser download and use `CHROMIUM_PATH=/usr/bin/chromium npm test` with its actual path. Playwright starts or reuses Vite on 5173. It uses a simulated camera device and checks connectivity, navigation, stream shutdown and history reset. See [manual checks](docs/development.md#manual-checks).

## Deploy independently

1. Deploy `backend/` on a Python host with HTTPS. Use Python 3.12, install with `pip install -r requirements.txt`, and start with `uvicorn app.main:app --host 0.0.0.0 --port "$PORT"` where the host supplies PORT. Configure the health probe at `/health`.
2. Import the GitHub repository into Vercel. Choose `main`, root directory `frontend`, Vite preset, Node 24, install command `npm ci`, build command `npm run build` and output directory `dist`. Set `VITE_API_URL` to the HTTPS API origin for the intended environment. Deploy or rebuild after changing it.
3. Set the API's `CORS_ORIGINS` to the actual frontend origin, for example `https://your-project.vercel.app`. Add approved preview origins individually if needed and restart the API. Do not use a wildcard.
4. Check the deployed dashboard's API status. Reload `/patient` directly to verify the SPA rewrite in [vercel.json](frontend/vercel.json). Test camera permission on HTTPS with a test device.

Neither service needs Google Drive. Vercel serves only the frontend. Production patient use requires privacy, security and clinical validation beyond this milestone.

## Next milestone

Define consent, authentication, file limits and deletion rules. Then build a test-only upload and frame extraction flow with an explicit preview, timestamps, failure handling and cleanup tests. Keep inference disabled until the data and evaluation protocol have been reviewed.
