import { useEffect, useState } from "react";
import { call } from "./api";
import DataSets from "./DataSets";
import Files from "./Files";
import Notes from "./Notes";
import type { Spec, State } from "./types";

const TABS = ["Data sets", "Incoming files", "Field notes"] as const;

export default function App() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Data sets");
  const [state, setState] = useState<State>();
  const [spec, setSpec] = useState<Spec>({ element: "cu", prospect: "", min_pct: 0.5 });
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);

  const update = (next: State) => { setState(next); setVersion((v) => v + 1); setError(""); };
  const run = (path: string, body?: unknown) =>
    call<State>(path, body).then(update).catch((e: Error) => setError(e.message));
  useEffect(() => { run("/api/state"); }, []);

  const waiting = state?.files.filter((f) => !f.loaded).length ?? 0;
  const held = state?.files.reduce((n, f) => n + f.held.length, 0) ?? 0;

  return (
    <main>
      <header>
        <div>
          <h1>Exploration data sets on request</h1>
          <p>Lab files go in with their own columns and units. Checked drill data comes out as a map and a download
            for geologists and models. All data is invented.</p>
        </div>
        <button onClick={() => { setSpec({ element: "cu", prospect: "", min_pct: 0.5 }); run("/api/reset", {}); }}>
          Reset sample data</button>
      </header>
      <nav>
        {TABS.map((t) => (
          <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>
            {t}{t === "Incoming files" && waiting + held > 0 && <span className="badge">{waiting + held}</span>}
          </button>
        ))}
      </nav>
      {error && <p className="error" role="alert">{error}</p>}
      {!state && <p>Loading…</p>}
      {state && tab === "Data sets" && <DataSets holes={state.holes} spec={spec} setSpec={setSpec} version={version} />}
      {state && tab === "Incoming files" && <Files files={state.files} update={update} run={run} />}
      {state && tab === "Field notes" && <Notes />}
    </main>
  );
}
