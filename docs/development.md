# Development guide

Start with the [local setup](../README.md#local-development). The API process runs from backend, and the frontend process runs from frontend. On Windows use the virtual environment executables under .venv\Scripts.

## Manual checks

- Open the dashboard at desktop and phone sizes. Navigate through all seven pages and refresh a nested route.
- Stop the local API and refresh the system status. It should report Unavailable. Restart it and refresh again to recover Connected. Check the API URL and allowed origins if a direct request succeeds while the browser fails.
- Open a short non-sensitive WebM clip. Confirm playback and close it. Check that history contains only the event label and time. Reload to clear it.
- With FFmpeg installed, generate a three-second test clip outside the checkout using `ffmpeg -f lavfi -i testsrc2=size=320x180:rate=12:duration=3 -c:v libx264 -pix_fmt yuv420p /tmp/carespace-demo.mp4`. Upload it at two samples per second. Expect 36 decoded frames and six JPEGs from 0.000 through 2.500 seconds. Open and download a frame, then delete results.
- Reject an empty file and a text file renamed to .mp4. Test an unsupported codec or damaged clip and confirm the UI returns a readable error. Check server logs if access or storage fails.
- Deny camera access and verify the error. Allow access on localhost or HTTPS, start a preview and leave the page. The browser camera indicator should turn off when no other tabs use the device.
- Provision the pinned YOLOX model and OpenCV pedestrian clip from backend with `python -m app.services.human_detection.assets --test-video` using the virtual environment. Convert the first three seconds of .fixtures/vtest.avi to MP4, sample at 2 fps, start Human Detection and compare original and annotated downloads. Confirm the track labels and frame-local IDs remain readable at phone width.
- Run backend tests with default settings. The regression sequence checks sample images without people, with one person, and with multiple people. It also checks entry, exit, short gaps, expiry, and a crossing near a sign. The sample helped tune the tracker. These checks are not an independent accuracy benchmark.
- Confirm notifications, messaging, acknowledgements, fall detection and training remain inactive.
- Run npm run build followed by npm run preview from frontend to inspect the static build. Without VITE_API_URL it should show Not configured. To check a connected preview, include the exact preview origin in CORS_ORIGINS and rebuild with VITE_API_URL pointing to the API.

## Connect the dataset during training

The owner stores the processed dataset in Google Drive at `MyDrive/Cognitive_Monitoring_Dataset/processed_dataset`. This is a Drive location, not a path available automatically in a cloud checkout. No dataset, download script or Drive credential is included. Skip this entire section for dashboard and API development.

1. In a future authorized training runtime, mount Drive using the runtime's supported authentication flow. Prefer read-only access. Keep the mount outside the checkout. Do not sync or copy it into the project.
2. Confirm the actual mount prefix. For example, if MyDrive appears at `/content/drive/MyDrive`, the full directory would be `/content/drive/MyDrive/Cognitive_Monitoring_Dataset/processed_dataset`. Other environments may use a different prefix.
3. In the repository root on that runtime, copy `ml/.env.example` to `ml/.env` if the latter does not exist. Set `CARESPACE_DATASET_DIR` to the absolute mounted directory, quoting the value if needed. Alternatively export the variable directly in the training process.
4. Load your own trusted file into the shell and check the mounted directory. Skip the first three lines if you exported the variable directly.

```sh
set -a
. ./ml/.env
set +a
python3 -c 'from ml.training.config import dataset_directory; dataset_directory(); print("Training directory found")'
```

The helper reads the process environment only when called. It rejects unset, relative and missing directories without creating anything. This check verifies directory availability only. Review permissions, file structure and labels separately before writing loaders. There is no training command yet.

## Adding features

Place new route components under frontend/src/pages and register them in the page list in frontend/src/main.jsx. Keep shared panels in frontend/src/components.jsx. Add FastAPI routers under backend/app/routes and include them in app/main.py. Limit CORS methods to the ones required. Add negative tests for every new data boundary, and check git status before committing to exclude private data and local configuration.
