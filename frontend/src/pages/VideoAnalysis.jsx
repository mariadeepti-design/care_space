import { useEffect, useState, useRef } from "react";
import { ScanLine, UploadCloud, Film, ShieldCheck, Trash2 } from "lucide-react";
import { Panel } from "../components";
import { videos, request, upload } from "../api";
import { LocalClip } from "./Preview";
import Gallery from "./Gallery";
import "./video.css";

const key = "care-video:" + videos;

export default function VideoAnalysis({ record }) {
  const [file, setFile] = useState(null);
  const [rate, setRate] = useState("1");
  const [limits, setLimits] = useState(null);
  const [offline, setOffline] = useState(!videos);
  const [id, setId] = useState(() => videos && sessionStorage.getItem(key));
  const [job, setJob] = useState(null);
  const [percent, setPercent] = useState(null);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState("");
  const detecting = starting || job?.detection?.status === "processing";
  const detected = job?.detection?.status === "complete";
  const [deleting, setDeleting] = useState(false);
  const input = useRef(null),
    xhr = useRef(null);
  const webm = file?.name.toLowerCase().endsWith(".webm");
  const busy =
    percent !== null || (id && !error && (!job || job.status === "processing"));
  const tooLarge = limits && file?.size > limits.max_bytes;

  useEffect(() => {
    if (!videos) return;
    request("/limits")
      .then((data) => {
        setLimits(data);
        setOffline(false);
      })
      .catch(() => setOffline(true));
    return () => xhr.current?.abort();
  }, [retry]);

  useEffect(() => {
    if (!id) return;
    let stopped = false,
      timer;
    async function poll() {
      try {
        const result = await request("/" + id);
        if (stopped) return;
        setJob(result);
        if (
          result.status === "processing" ||
          result.detection?.status === "processing"
        )
          timer = setTimeout(poll, 650);
      } catch (e) {
        if (!stopped) setError(e.message || "Could not retrieve results.");
      }
    }
    poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [id, retry]);

  function choose(clip) {
    if (!clip) return;
    setError("");
    if (!/\.(mp4|mov|webm)$/i.test(clip.name))
      return setError(
        "Choose MP4 or MOV for extraction, or WebM for local preview.",
      );
    if (!clip.size)
      return setError("This video is empty. Select a different file.");
    setFile(clip);
  }

  function start(e) {
    e.preventDefault();
    setError("");
    setPercent(0);
    xhr.current = upload(
      file,
      rate,
      setPercent,
      (newId) => {
        sessionStorage.setItem(key, newId);
        setId(newId);
        setPercent(null);
      },
      (message) => {
        setError(message);
        setPercent(null);
      },
    );
  }

  async function detect() {
    setStarting(true);
    setStartError("");
    try {
      const detection = await request("/" + id + "/detections", "POST");
      setJob((previous) => ({ ...previous, detection }));
      setRetry((n) => n + 1);
    } catch (e) {
      setStartError(e.message);
    } finally {
      setStarting(false);
    }
  }

  function reset() {
    setStartError("");
    sessionStorage.removeItem(key);
    setFile(null);
    setId(null);
    setJob(null);
    setError("");
  }

  async function remove() {
    if (!window.confirm("Delete the saved frames and metadata for this clip?"))
      return;
    setDeleting(true);
    try {
      await request("/" + id, "DELETE");
      reset();
    } catch (e) {
      setError(e.message);
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="analysis">
      <Panel
        title={
          detected
            ? "Human detection complete"
            : job?.status === "complete"
              ? "Extraction complete"
              : "Video & frame extraction"
        }
        action={
          id && !busy && !detecting ? (
            <div className="job-actions">
              <button className="secondary" disabled={deleting} onClick={reset}>
                Choose another video
              </button>
              <button
                className="secondary"
                disabled={deleting}
                onClick={remove}
              >
                <Trash2 size={16} />
                {deleting ? "Deleting…" : "Delete results"}
              </button>
            </div>
          ) : null
        }
      >
        {!file && !id && (
          <div
            className="drop"
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              choose(e.dataTransfer.files[0]);
            }}
          >
            <span className="tile mint">
              <UploadCloud size={27} />
            </span>
            <strong>Drop a video here</strong>
            <p>
              MP4 or MOV{" "}
              {limits && "· Up to " + limits.max_bytes / 1048576 + " MiB"}
              <br />
              WebM supports local preview only.
            </p>
            <button className="primary" onClick={() => input.current.click()}>
              Choose video
            </button>
            <input
              hidden
              ref={input}
              type="file"
              accept=".mp4,.mov,.webm,video/mp4,video/quicktime,video/webm"
              onChange={(e) => {
                choose(e.target.files[0]);
                e.target.value = "";
              }}
            />
          </div>
        )}
        {file && !id && (
          <>
            <div className="file-row">
              <Film size={19} />
              <strong>{file.name}</strong>
              <span>{(file.size / 1048576).toFixed(2)} MiB</span>
              <button disabled={busy} onClick={reset}>
                Close preview
              </button>
            </div>
            <LocalClip file={file} record={record} />
            {webm ? (
              <p>WebM is available for local preview only.</p>
            ) : tooLarge ? (
              <p role="alert">
                Exceeds the {limits.max_bytes / 1048576} MiB upload limit.
                Preview only.
              </p>
            ) : (
              <form className="controls" onSubmit={start}>
                <label>
                  Samples per second
                  <input
                    type="number"
                    min="0.1"
                    max="10"
                    step="0.1"
                    required
                    value={rate}
                    disabled={busy}
                    onChange={(e) => setRate(e.target.value)}
                  />
                </label>
                <p>0.1–10 fps · Up to {limits?.max_samples ?? 300} images</p>
                <button className="primary" disabled={!limits || busy}>
                  <UploadCloud size={19} />
                  Upload & extract
                </button>
              </form>
            )}
          </>
        )}
        {busy && (
          <div className="progress" role="status">
            {percent !== null
              ? "Uploading " + percent + "%"
              : job?.progress
                ? "Extracting frames " + job.progress + "%"
                : "Validating and decoding video…"}
            <progress
              max="100"
              value={percent ?? (job?.progress || undefined)}
            />
          </div>
        )}
        {offline && (
          <p role="alert">
            Extraction service unavailable. Local playback still works.{" "}
            {videos && (
              <button onClick={() => setRetry(retry + 1)}>Reconnect</button>
            )}
          </p>
        )}
        {(error || job?.status === "failed") && (
          <p role="alert">{error || job.error}</p>
        )}
        {id && error && (
          <button
            onClick={() => {
              setError("");
              setRetry(retry + 1);
            }}
          >
            Retry connection
          </button>
        )}
        {job?.status === "complete" && !detected && !detecting && (
          <>
            <div className="run-detection">
              <div>
                <strong>Find people across frames</strong>
                <p>
                  Detect people and follow their movement through all{" "}
                  {job.extracted_count} samples.
                </p>
              </div>
              <button
                className="primary"
                disabled={deleting || !!error}
                onClick={detect}
              >
                <ScanLine size={19} />
                Human Detection
              </button>
            </div>
            {(startError || job.detection?.error) && (
              <p role="alert">{startError || job.detection.error}</p>
            )}
          </>
        )}
        {detecting && !error && (
          <div className="progress" role="status">
            Detecting people · {job.detection?.processed || 0} of{" "}
            {job.extracted_count} frames
            <progress max="100" value={job.detection?.progress || undefined} />
          </div>
        )}
        {job?.status === "complete" ? (
          <p className="notice">
            <ShieldCheck size={18} />
            Saved frames remain accessible by link until deletion or expiry
            {limits ? " after " + limits.retention_hours + " hours" : ""}.
            Choosing another video keeps these results.
          </p>
        ) : (
          <p className="notice">
            <ShieldCheck size={20} />
            Only upload non-sensitive test clips. Previews stay local until
            upload. The server removes the original after processing. Saved
            results remain accessible by link until deleted or cleaned up
            {limits ? " after " + limits.retention_hours + " hours" : ""}.
            Choosing another video keeps saved results.
          </p>
        )}
      </Panel>
      {job?.status === "complete" && <Gallery job={job} id={id} />}
    </div>
  );
}
