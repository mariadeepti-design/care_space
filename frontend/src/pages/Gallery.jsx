import { useRef, useState } from "react";
import {
  Download,
  X,
  ChevronLeft,
  ChevronRight,
  Maximize2,
} from "lucide-react";
import { videos } from "../api";
import { Panel } from "../components";

function timestamp(frame) {
  return frame.timestamp_seconds.toFixed(3) + " s";
}

export default function Gallery({ job, id }) {
  const [index, select] = useState(0);
  const modal = useRef(null);
  const url = (i) => videos + "/" + id + "/frames/" + i;
  const current = job.frames[index];
  const metrics = [
    ["Duration", job.duration_seconds.toFixed(3) + " s"],
    ["Average FPS", job.fps.toFixed(2)],
    ["Resolution", job.width + " × " + job.height],
    ["Total frames", job.total_frames],
    ["Extracted", job.extracted_count],
  ];
  const download = (i) => (
    <a
      aria-label={"Download frame " + (i + 1)}
      href={url(i) + "?download=true"}
    >
      <Download size={18} />
    </a>
  );
  function step(offset) {
    select((i) => (i + offset + job.frames.length) % job.frames.length);
  }
  return (
    <>
      <dl className="metrics">
        {metrics.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <Panel
        title="Frame gallery"
        action={
          <span className="badge mint">{job.sample_fps} fps sampling</span>
        }
      >
        <div className="gallery">
          {job.frames.map((frame, i) => (
            <figure key={i}>
              <button
                aria-label={"Preview frame " + (i + 1)}
                onClick={() => {
                  select(i);
                  modal.current.showModal();
                }}
              >
                <img
                  loading="lazy"
                  src={url(i)}
                  alt={"Source frame " + (frame.source_index + 1)}
                />
                <Maximize2 size={18} />
              </button>
              <figcaption>
                <strong>#{frame.source_index + 1}</strong>
                <span>{timestamp(frame)}</span>
                {download(i)}
              </figcaption>
            </figure>
          ))}
        </div>
      </Panel>
      <dialog
        ref={modal}
        className="viewer"
        aria-label="Frame preview"
        onKeyDown={(e) => {
          if (e.key === "ArrowRight") step(1);
          if (e.key === "ArrowLeft") step(-1);
        }}
      >
        <div className="row">
          <h2>Source frame #{current.source_index + 1}</h2>
          <button
            aria-label="Close frame"
            onClick={() => modal.current.close()}
          >
            <X />
          </button>
        </div>
        <img src={url(index)} alt="Selected frame" />
        <div className="row">
          <button aria-label="Previous frame" onClick={() => step(-1)}>
            <ChevronLeft />
          </button>
          <strong>{timestamp(current)}</strong>
          {download(index)}
          <button aria-label="Next frame" onClick={() => step(1)}>
            <ChevronRight />
          </button>
        </div>
        <p>
          PTS {current.pts} · Time base {current.time_base} s
        </p>
      </dialog>
    </>
  );
}
