import { History, CirclePlay, Video } from "lucide-react";

export function Empty({ icon: Icon = History, title, children }) {
  return (
    <div className="empty">
      <span className="tile">
        <Icon size={26} />
      </span>
      <strong>{title}</strong>
      <p>{children}</p>
    </div>
  );
}

export function HistoryList({ events }) {
  if (!events.length)
    return (
      <Empty title="No activity yet">
        Video and camera previews will appear here.
      </Empty>
    );
  return (
    <ul>
      {events.map(({ label, time }, i) => (
        <li key={i}>
          {label.startsWith("Camera") ? <Video /> : <CirclePlay />}
          {label}
          <time dateTime={time.toISOString()}>{time.toLocaleString()}</time>
        </li>
      ))}
    </ul>
  );
}

export function Panel({ title, children, action }) {
  return (
    <section className="panel">
      <div className="row">
        <h2>{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}
