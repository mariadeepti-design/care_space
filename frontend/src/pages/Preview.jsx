import { useEffect, useState, useRef } from "react";
import { Video, Upload, ShieldCheck } from "lucide-react";
import { Empty, Panel } from "../components";

function Media({ live, url, record }) {
  const player = useRef(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const video = player.current;
    let disposed = false,
      stream;
    if (live) {
      async function connect() {
        try {
          stream = await navigator.mediaDevices.getUserMedia({
            video: true,
            audio: false,
          });
          if (disposed) {
            stream.getTracks().forEach((track) => track.stop());
            return;
          }
          stream.getVideoTracks()[0].onended = () =>
            setError(
              "The camera disconnected. Close the preview and try again.",
            );
          video.srcObject = stream;
        } catch {
          if (!disposed)
            setError(
              "Camera unavailable. Check camera access and use HTTPS or localhost.",
            );
        }
      }
      connect();
    }
    return () => {
      disposed = true;
      stream?.getTracks().forEach((track) => track.stop());
      video.srcObject = null;
    };
  }, [live]);
  return (
    <>
      <video
        ref={player}
        playsInline
        muted={!!live}
        autoPlay={!!live}
        controls={!live}
        src={live ? undefined : url}
        onLoadedData={() =>
          record(live ? "Camera preview started" : "Video preview opened")
        }
        onError={() =>
          setError(
            "Preview unavailable. Try a browser-compatible MP4 or WebM clip.",
          )
        }
      />
      {error && <p role="alert">{error}</p>}
    </>
  );
}

export default function Preview({ live, record }) {
  const [source, setSource] = useState(null);
  const input = useRef(null);
  useEffect(
    () => () => {
      if (source && !live) URL.revokeObjectURL(source);
    },
    [source, live],
  );
  return (
    <>
      <Panel title={live ? "Camera preview" : "Local video preview"}>
        {source ? (
          <Media live={live} url={source} record={record} />
        ) : (
          <Empty
            icon={live ? Video : Upload}
            title={live ? "Camera is off" : "Choose a test video"}
          >
            {live
              ? "Allow camera access to see a local preview without audio."
              : "Open an MP4 or WebM clip supported by your browser."}
          </Empty>
        )}
        <input
          type="file"
          hidden
          ref={input}
          accept="video/mp4,video/webm"
          onChange={(e) => {
            const file = e.target.files[0];
            if (file) setSource(URL.createObjectURL(file));
            e.target.value = "";
          }}
        />
        <button
          className="primary center"
          onClick={() =>
            source
              ? setSource(null)
              : live
                ? setSource(true)
                : input.current.click()
          }
        >
          {source ? "Close preview" : live ? "Start camera" : "Choose video"}
        </button>
      </Panel>
      <p className="notice">
        <ShieldCheck size={20} />
        Preview only. Media stays in your browser. Activity recognition, fall
        detection and alerts are off.
      </p>
    </>
  );
}
