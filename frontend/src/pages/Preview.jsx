import { useEffect, useState, useRef } from "react";
import { Video, ShieldCheck } from "lucide-react";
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
            "Preview unavailable. This browser may lack the codec. You can still try extraction for MP4 or MOV.",
          )
        }
      />
      {error && <p role="alert">{error}</p>}
    </>
  );
}

export default function Camera({ record }) {
  const [active, setActive] = useState(false);
  return (
    <>
      <Panel title="Camera preview">
        {active ? (
          <Media live record={record} />
        ) : (
          <Empty icon={Video} title="Camera is off">
            Allow camera access to see a local preview without audio.
          </Empty>
        )}
        <button className="primary center" onClick={() => setActive(!active)}>
          {active ? "Close preview" : "Start camera"}
        </button>
      </Panel>
      <p className="notice">
        <ShieldCheck size={20} />
        Preview only. Camera video stays in this browser. Detection and alerts
        are off.
      </p>
    </>
  );
}

export function LocalClip({ file, record }) {
  const [url, setUrl] = useState(null);
  useEffect(() => {
    const objectUrl = URL.createObjectURL(file);
    setUrl(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [file]);
  return url && <Media url={url} record={record} />;
}
