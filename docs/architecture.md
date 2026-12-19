# Architecture and boundaries

## Current runtime

The browser loads the React single-page app. React Router selects a page, the shared shell owns temporary event history, and Dashboard checks FastAPI on mount and on manual refresh. The five-second timeout, failed requests and unexpected health payloads produce an unavailable state. The health response describes HTTP service liveness only.

Media remains separate from this request path. Video Analysis uses a temporary object URL. Live Monitoring requests only a camera track after user action. Closing the preview or leaving its route revokes the URL or stops the tracks. No backend media endpoint, database, patient identity, alert queue, training worker or inference runtime exists.

## Planned pipeline

| Boundary | Future responsibility |
| --- | --- |
| backend/app/services/video_upload | Authorize the request, validate container, size and duration, and assign an opaque job ID with a deletion deadline |
| backend/app/services/frame_extraction | Decode bounded batches and retain source timestamps and coordinate transforms |
| ml/pipeline/human_detection | Locate people per frame |
| ml/pipeline/pose_estimation | Extract keypoints with visibility and confidence information |
| ml/pipeline/tracking | Associate multiple people across frames using session-scoped IDs |
| ml/pipeline/activity_recognition | Classify temporal windows per track and handle insufficient evidence |
| ml/pipeline/fall_detection | Identify possible falls with validated temporal rules and an uncertainty policy |
| backend/app/services/alerts | Route reviewable alerts, deduplicate events and record acknowledgement time and role |

Keep compute-intensive jobs outside the web request loop. Version the inputs, model artifacts and event schema before adding workers. A track ID cannot establish patient identity. Define secure enrollment, patient-to-caregiver permissions, audit logging, retention and deletion before handling real care data.

## Training and evaluation

Keep training and evaluation offline in ml/training and ml/evaluation. Reserve ml/datasets for future adapters or manifests and ml/models for ignored local artifacts. Keep raw data and weights outside Git. Review labels, consent and the actual dataset organization before choosing loaders. Split by participant or recording group to prevent leakage. Plan per-class activity evaluation, missed falls, false alarms per observation hour and time to alert. Only publish results from reproducible held-out evaluations.
