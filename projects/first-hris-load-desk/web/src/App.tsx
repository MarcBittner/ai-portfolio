import { useEffect, useState } from "react";
import { compute, fresh, type Desk, type State } from "./core/desk";
import { showDate, weekday } from "./core/dates";
import { Decision } from "./Decision";
import { Exports } from "./Exports";
import { FileTab } from "./FileTab";
import { Rules } from "./Rules";
import { restore, save } from "./saved";

/** Returns false when the change was refused and the reason is on the page. */
export type Change = (f: (s: State) => State) => boolean;
export interface TabProps { desk: Desk; state: State; change: Change }
const TABS = { decision: "Load decision", rules: "Rules", exports: "Exports", file: "Load file" } as const;
type Tab = keyof typeof TABS;
const tabNow = (): Tab => { const t = location.hash.slice(1); return Object.hasOwn(TABS, t) ? (t as Tab) : "decision"; };

export function App() {
  const [desk, setDesk] = useState(() => compute(restore()));
  const [tab, showTab] = useState<Tab>(tabNow);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(true);
  const { state } = desk;
  // The page name is in the address, so Back, Forward and reload stay inside the app.
  useEffect(() => {
    const follow = () => { showTab(tabNow()); setError(""); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);
  const setTab = (t: Tab) => { if (t !== tab) location.hash = t; };

  const change: Change = (f) => {
    try {
      const next = compute(f(state));
      setDesk(next); setSaved(save(next.state)); setError("");
      return true;
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); return false; }
  };
  const props = { desk, state, change };
  return (
    <>
      <header>
        <div className="wrap head">
          <div>
            <h1>First HRIS load desk</h1>
            <p className="what">For the person who puts in the first HR system. The staff lists disagree. See which divisions can load before pay day, and what to ask whom first.</p>
            <p className="small">As at {weekday(state.policy.asOf)} {showDate(state.policy.asOf)}. First pay day from the new system: {weekday(state.policy.payDate)} {showDate(state.policy.payDate)}.</p>
          </div>
          <button onClick={() => { const s = compute(fresh()); setDesk(s); setSaved(save(s.state)); setError(""); setTab("decision"); }}>Reset sample data</button>
        </div>
        <nav className="wrap" aria-label="Pages">
          {(Object.keys(TABS) as Tab[]).map((t) => <button key={t} aria-current={tab === t ? "page" : undefined} onClick={() => setTab(t)}>{TABS[t]}</button>)}
        </nav>
      </header>
      <main className="wrap">
        {error && <p className="alert error" role="alert">{error}</p>}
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
