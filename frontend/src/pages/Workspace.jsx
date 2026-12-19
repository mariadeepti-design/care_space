import {
  MessageCircle,
  BellRing,
  ClipboardList,
  BrainCircuit,
  Database,
  ChartNoAxesCombined,
} from "lucide-react";
import { Panel, Empty, HistoryList } from "../components";

function Messages({ caregiver = false }) {
  return (
    <Panel title={caregiver ? "Patient messages" : "My messages"}>
      <Empty icon={MessageCircle} title="Messaging unavailable">
        {caregiver
          ? "Patient messages and sent times"
          : "Messages from your care team"}{" "}
        will appear here.
      </Empty>
    </Panel>
  );
}

function Activity() {
  return (
    <Panel title="Activity history">
      <Empty title="No recorded activities">
        Activity types and timestamps will appear here once detection is
        connected.
      </Empty>
    </Panel>
  );
}

export function Patient() {
  return (
    <>
      <section className="intro">
        <h2>My care</h2>
        <p>
          This preview is not linked to a patient account. Monitoring and fall
          alerts are off.
        </p>
      </section>
      <div className="columns">
        <Messages />
        <Activity />
      </div>
    </>
  );
}

export function Caregiver() {
  return (
    <>
      <Panel
        title="Possible fall alerts"
        action={
          <button className="secondary" disabled>
            Acknowledge
          </button>
        }
      >
        <Empty icon={BellRing} title="Alerts are inactive">
          Patient, event time and acknowledgement status will appear here.
        </Empty>
      </Panel>
      <div className="columns">
        <Activity />
        <Messages caregiver />
      </div>
    </>
  );
}

export function Training() {
  return (
    <>
      <section className="intro">
        <h2>Training workspace</h2>
        <p>
          Training and evaluation are planned for a later milestone. No dataset
          is required for this preview.
        </p>
      </section>
      <div className="columns">
        <Panel title="Training runs">
          <Empty icon={BrainCircuit} title="No runs available">
            Results will be shown after a model is trained and evaluated.
          </Empty>
        </Panel>
        <Panel title="Dataset">
          <Empty icon={Database} title="External storage">
            Configure the Drive mount in your training environment. The
            dashboard does not access it.
          </Empty>
        </Panel>
      </div>
    </>
  );
}

export function Reports({ events }) {
  return (
    <>
      <Panel title="Session history">
        <p>Up to 100 preview events in this tab. Reloading clears this list.</p>
        <HistoryList events={events} />
      </Panel>
      <div className="columns">
        <Panel title="Activity reports">
          <Empty icon={ChartNoAxesCombined} title="No reports available">
            Reports require activity recognition.
          </Empty>
        </Panel>
        <Panel title="Alert history">
          <Empty icon={ClipboardList} title="No alert records">
            Fall detection is inactive.
          </Empty>
        </Panel>
      </div>
    </>
  );
}
