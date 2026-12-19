import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  NavLink,
  Routes,
  Route,
  Navigate,
  useLocation,
} from "react-router-dom";
import { useEffect, useRef, useState } from "react";
import {
  LayoutDashboard,
  Video,
  FileVideo,
  UserRound,
  Users,
  BrainCircuit,
  ChartNoAxesCombined,
  HeartPulse,
  Menu,
  X,
  CalendarDays,
  Bell,
  CircleHelp,
  ShieldCheck,
} from "lucide-react";
import Dashboard from "./pages/Dashboard";
import { Training, Caregiver, Patient, Reports } from "./pages/Workspace";
import VideoAnalysis from "./pages/VideoAnalysis";
import Camera from "./pages/Preview";
import "@fontsource-variable/manrope";
import "./style.css";

const pages = [
  ["/", "Dashboard", LayoutDashboard, Dashboard, "Workspace"],
  ["/video", "Video Analysis", FileVideo, VideoAnalysis],
  ["/live", "Live Monitoring", Video, Camera],
  ["/patient", "Patient Portal", UserRound, Patient, "Care portals"],
  ["/caregiver", "Caregiver Portal", Users, Caregiver],
  ["/training", "Model Training", BrainCircuit, Training, "Insights"],
  ["/reports", "Reports and History", ChartNoAxesCombined, Reports],
];

function App() {
  const { pathname } = useLocation();
  const title = pages.find(([path]) => path === pathname)?.[1] ?? "Dashboard";
  const [menu, setMenu] = useState(false);
  const [events, setEvents] = useState([]);
  const help = useRef(null),
    notifications = useRef(null);
  useEffect(() => {
    document.title = title + " · CareSpace";
    setMenu(false);
    window.scrollTo(0, 0);
  }, [title]);
  function record(label) {
    setEvents((prev) => [{ label, time: new Date() }, ...prev].slice(0, 100));
  }
  return (
    <div
      onKeyDown={(e) => {
        if (e.key === "Escape") setMenu(false);
      }}
    >
      {menu && (
        <button
          className="shade"
          aria-label="Dismiss menu"
          onClick={() => setMenu(false)}
        />
      )}
      <aside className={menu ? "open" : ""}>
        <div className="brand">
          <span>
            <HeartPulse size={26} />
          </span>
          CareSpace
          <button
            className="mobile"
            aria-label="Close navigation"
            onClick={() => setMenu(false)}
          >
            <X />
          </button>
        </div>
        <nav>
          {pages.map(([path, name, Icon, , group]) => (
            <div key={path}>
              {group && <h3>{group}</h3>}
              <NavLink to={path} onClick={() => setMenu(false)}>
                <Icon size={20} />
                {name}
              </NavLink>
            </div>
          ))}
        </nav>
        <button
          className="help"
          onClick={() => {
            setMenu(false);
            help.current.showModal();
          }}
        >
          <CircleHelp size={20} /> Help & guidance
        </button>
      </aside>
      <div className="body">
        <header>
          <button
            className="mobile"
            aria-label="Open navigation"
            aria-expanded={menu}
            onClick={() => setMenu(true)}
          >
            <Menu />
          </button>
          <h1>{title}</h1>
          <span className="date">
            <CalendarDays size={17} />
            {new Date().toLocaleDateString("en-US", {
              weekday: "short",
              month: "short",
              day: "numeric",
              year: "numeric",
            })}
          </span>
          <button
            aria-label="Notifications"
            className="bell"
            onClick={() => notifications.current.showModal()}
          >
            <Bell size={21} />
          </button>
          <span className="avatar">CS</span>
        </header>
        <main>
          <Routes>
            {pages.map(([path, , , Page]) => (
              <Route
                path={path}
                key={path}
                element={
                  <Page
                    key={path}

                    record={record}
                    events={events}
                  />
                }
              />
            ))}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
      <dialog ref={help} aria-label="Help and guidance">
        <ShieldCheck size={32} />
        <h2>Using CareSpace</h2>
        <p>
          Choose Video Analysis to open a local clip or Live Monitoring to
          preview a camera. Previews stay local. Upload & extract sends the
          selected clip to the API. Reload to clear preview history.
        </p>
        <p>
          This development version cannot detect falls, monitor safety or
          contact a caregiver. Use only non-sensitive test media.
        </p>
        <form method="dialog">
          <button className="primary">Close</button>
        </form>
      </dialog>
      <dialog ref={notifications} aria-label="Notifications">
        <Bell />
        <h2>Notifications</h2>
        <p>
          Alert delivery is not connected. No notifications can be received yet.
        </p>
        <form method="dialog">
          <button className="primary">Close</button>
        </form>
      </dialog>
    </div>
  );
}
createRoot(document.getElementById("root")).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
