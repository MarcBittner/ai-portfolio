import { useState } from "react";
import { compute, fresh, type Desk, type State } from "./core/desk";
import { showDate, weekday } from "./core/dates";
import { Decision } from "./Decision";
import { Exports } from "./Exports";
import { FileTab } from "./FileTab";
import { Rules } from "./Rules";
import { restore, save } from "./saved";

export type Change = (f: (s: State) => State) => void;
export interface TabProps { desk: Desk; state: State; change: Change }
const TABS = { decision: "Load decision", rules: "Rules", exports: "Exports", file: "Load file" } as const;
type Tab = keyof typeof TABS;

export function App() {
  const [desk, setDesk] = useState(() => compute(restore()));
  const [tab, setTab] = useState<Tab>("decision");
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(true);
  const { state } = desk;

  const change: Change = (f) => {
    try {
      const next = compute(f(state));
      setDesk(next); setSaved(save(next.state)); setError("");
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  };
  const props = { desk, state, change };
  return (
    <>
      <header>
        <div className="wrap head">
          <div>
            <h1>First HRIS load desk</h1>
            <p>As at {weekday(state.policy.asOf)} {showDate(state.policy.asOf)}. First pay day from the new system: {weekday(state.policy.payDate)} {showDate(state.policy.payDate)}.</p>
          </div>
          <button onClick={() => { const s = compute(fresh()); setDesk(s); setSaved(save(s.state)); setError(""); setTab("decision"); }}>Reset sample data</button>
        </div>
        <nav className="wrap" aria-label="Pages">
          {(Object.keys(TABS) as Tab[]).map((t) => <button key={t} aria-current={tab === t ? "page" : undefined} onClick={() => { setTab(t); setError(""); }}>{TABS[t]}</button>)}
        </nav>
      </header>
      <main className="wrap">
        {error && <p className="alert" role="alert">{error}</p>}
        {!saved && <p className="alert">This browser has no room to keep your work. It lasts until you close or reload the page.</p>}
        {tab === "decision" && <Decision {...props} toFile={() => setTab("file")} />}
        {tab === "rules" && <Rules {...props} />}
        {tab === "exports" && <Exports {...props} />}
        {tab === "file" && <FileTab {...props} />}
      </main>
      <footer className="wrap muted small">Invented studio, people and figures. Your exports and answers stay in this browser tab. The server never receives them.</footer>
    </>
  );
}
