import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import {
  Upload,
  Video,
  UserRound,
  Users,
  BrainCircuit,
  ArrowUpRight,
  ArrowRight,
  Server,
  ScanLine,
  BellRing,
  RefreshCw,
} from "lucide-react";
import { Panel, HistoryList } from "../components";

const cards = [
  [
    "/patient",
    UserRound,
    "Patient Portal",
    "Messages and personal activity",
    "mint",
  ],
  [
    "/caregiver",
    Users,
    "Caregiver Portal",
    "Patient alerts and care updates",
    "blue",
  ],
  [
    "/training",
    BrainCircuit,
    "Model Training",
    "Datasets and training runs",
    "purple",
  ],
];
const api =
  import.meta.env.VITE_API_URL?.replace(/\/$/, "") ||
  (import.meta.env.DEV ? "" : null);

function Status() {
  const [state, setState] = useState("Checking");
  const [attempt, refresh] = useState(0);
  useEffect(() => {
    if (api === null) {
      setState("Not configured");
      return;
    }
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 5000);
    let mounted = true;
    setState("Checking");
    fetch(api + "/health", { signal: controller.signal, cache: "no-store" })
      .then(async (response) => {
        const data = await response.json();
        if (mounted)
          setState(
            response.ok && data.service === "carespace" && data.status === "ok"
              ? "Connected"
              : "Unavailable",
          );
      })
      .catch(() => {
        if (mounted) setState("Unavailable");
      })
      .finally(() => clearTimeout(timeout));
    return () => {
      mounted = false;
      controller.abort();
      clearTimeout(timeout);
    };
  }, [attempt]);
  return (
    <Panel
      title="System status"
      action={
        <button
          aria-label="Refresh API status"
          onClick={() => refresh(attempt + 1)}
        >
          <RefreshCw size={17} />
        </button>
      }
    >
      <ul aria-live="polite">
        {[
          [Server, "Backend API", state],
          [ScanLine, "Detection model", "Not loaded"],
          [BellRing, "Fall alerts", "Inactive"],
        ].map(([Icon, label, status]) => (
          <li key={label}>
            <Icon size={19} />
            {label}
            <span className={"badge " + (status === "Connected" ? "mint" : "")}>
              {status}
            </span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

export default function Dashboard({ events }) {
  return (
    <>
      <section className="hero">
        <h2>
          Welcome to <span>CareSpace</span>
        </h2>
        <p>Your workspace for human activity recognition and fall detection.</p>
        <div className="actions">
          <Link className="primary" to="/video">
            <Upload size={18} />
            Open video
          </Link>
          <Link className="secondary" to="/live">
            <Video size={19} />
            Live monitoring
          </Link>
        </div>
      </section>
      <h2 className="quick">Quick access</h2>
      <div className="cards">
        {cards.map(([path, Icon, title, details, color]) => (
          <Link className="card panel" key={path} to={path}>
            <div className="row">
              <span className={"tile " + color}>
                <Icon size={24} />
              </span>
              <ArrowUpRight size={20} />
            </div>
            <h2>{title}</h2>
            <p>{details}</p>
          </Link>
        ))}
      </div>
      <div className="columns">
        <Panel
          title="Recent activity"
          action={
            <Link to="/reports">
              View history <ArrowRight size={16} />
            </Link>
          }
        >
          <HistoryList events={events.slice(0, 3)} />
        </Panel>
        <Status />
      </div>
    </>
  );
}
