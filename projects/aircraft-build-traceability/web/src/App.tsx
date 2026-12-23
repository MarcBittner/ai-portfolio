import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import { UnitDetail } from "./UnitDetail";
import { Feed, History, Trace } from "./Panels";
import type { State } from "./types";
import { STATUS_LABEL } from "./view";

const TABS = ["Build records", "Trace a lot", "Supplier feed", "Record history"] as const;
export type Run = (work: () => Promise<unknown>, done?: string) => Promise<void>;

export function App() {
  const [state, setState] = useState<State>();
  const [tab, setTab] = useState<(typeof TABS)[number]>("Build records");
  const [badge, setBadge] = useState("TECH-14");
  const [serial, setSerial] = useState("BM-0103");
  const [notice, setNotice] = useState<{ ok: boolean; text: string }>();

  const load = useCallback(async () => setState(await call<State>("/state")), []);
  useEffect(() => {
    load().catch((e: Error) => setNotice({ ok: false, text: e.message }));
  }, [load]);

  const run: Run = async (work, done) => {
    try {
      await work();
      setNotice(done ? { ok: true, text: done } : undefined);
    } catch (e) {
      setNotice({ ok: false, text: (e as Error).message });
    }
    await load();
  };

  if (!state) return <main><p>{notice?.text ?? "Loading the build records…"}</p></main>;
  const unit = state.units.find((u) => u.serial === serial) ?? state.units[0];

  return (
    <main>
      <header>
        <h1>Can this battery module ship, and can you prove why?</h1>
        <p>As-built records for an electric aircraft battery module: lots, torque values, nonconformances, release. All data is invented.</p>
        <div className="row">
          <label>Signing as{" "}
            <select value={badge} onChange={(e) => setBadge(e.target.value)}>
              {Object.entries(state.people).map(([id, role]) => <option key={id} value={id}>{id} ({role})</option>)}
            </select>
          </label>
          <button className="quiet" onClick={() => run(() => call("/reset", {}), "Sample data reset.")}>Reset sample data</button>
        </div>
        <nav className="row">
          {TABS.map((t) => <button key={t} className={t === tab ? "on" : "quiet"} onClick={() => { setTab(t); setNotice(undefined); }}>{t}</button>)}
        </nav>
      </header>

      {notice && <p role="status" className={`notice ${notice.ok ? "ok" : "bad"}`}>{notice.text}</p>}

      {tab === "Build records" && (
        <div className="split">
          <ul className="units">
            {state.units.map((u) => (
              <li key={u.serial}>
                <button className={`unit ${u.serial === unit.serial ? "picked" : ""}`} onClick={() => { setSerial(u.serial); setNotice(undefined); }}>
                  <strong>{u.serial}</strong>
                  <span className={`tag ${u.status}`}>{STATUS_LABEL[u.status]}</span>
                  <small>{u.blockers[0] ?? "No open items"}{u.blockers.length > 1 ? ` (+${u.blockers.length - 1} more)` : ""}</small>
                </button>
              </li>
            ))}
          </ul>
          <UnitDetail key={unit.serial} unit={unit} badge={badge} run={run} />
        </div>
      )}
      {tab === "Trace a lot" && <Trace lots={state.lots} units={state.units} badge={badge} run={run} />}
      {tab === "Supplier feed" && <Feed inbox={state.inbox} left={state.deliveries_left} run={run} />}
      {tab === "Record history" && <History events={state.events} run={run} />}
    </main>
  );
}
