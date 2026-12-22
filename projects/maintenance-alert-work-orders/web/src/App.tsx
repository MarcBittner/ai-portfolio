import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import { MachinePanel } from "./Machine";
import { Release } from "./Release";
import type { Board } from "./types";
import { changes } from "./view";

export function App() {
  const [board, setBoard] = useState<Board>();
  const [selected, setSelected] = useState("P-104");
  const [round, setRound] = useState(0);
  const [error, setError] = useState("");

  const refresh = useCallback(() => call<Board>("/api/board").then(setBoard, (e) => setError(e.message)), []);
  useEffect(() => void refresh(), [refresh]);

  const machine = board?.machines.find((m) => m.id === selected);
  const alerts = board?.machines.filter((m) => m.alert).length;

  return (
    <main>
      <header>
        <div>
          <h1>Maintenance alerts to work orders</h1>
          <p>Catch a failing machine from its sensor readings, draft the work order from past repairs, and let no model change reach technicians until it passes a test.</p>
        </div>
        <button className="quiet" onClick={async () => { await call("/api/reset", undefined, "POST"); setSelected("P-104"); setRound(round + 1); refresh(); }}>
          Reset sample data
        </button>
      </header>
      {error && <p role="alert">{error}</p>}
      {board && (
        <div key={round}>
          <p className="banner">
            Production version <b>{board.version}</b> ({board.versions[board.version]}) raises <b>{alerts} {alerts === 1 ? "alert" : "alerts"}</b> on {board.machines.length} machines.
          </p>
          <ol className="steps">
            <li>Under <b>Release check</b>, run the check on v2 and promote it.</li>
            <li>Open <b>P-104</b> and draft a work order.</li>
            <li>Reject it with the real cause, or approve it.</li>
            <li>Check v3 and v4 and see why each is blocked.</li>
          </ol>
          <h2>Machines</h2>
          <div className="scroll">
            <table>
              <thead><tr><th>Machine</th><th>Area</th><th>Vibration</th><th>Temperature</th><th>Current</th><th>Alert</th></tr></thead>
              <tbody>
                {board.machines.map((m) => {
                  const [vib, temp, amps] = changes(m.change);
                  return (
                    <tr key={m.id} className={m.id === selected ? "picked" : ""}>
                      <td><button className="link" onClick={() => setSelected(m.id)}>{m.id}</button> {m.name}</td>
                      <td>{m.area}</td>
                      <td>{m.now[0].toFixed(1)} mm/s <small>{vib}</small></td>
                      <td>{m.now[1].toFixed(0)} °C <small>{temp}</small></td>
                      <td>{m.now[2].toFixed(1)} A <small>{amps}</small></td>
                      <td>{m.alert ? <span className="tag bad">Alert</span> : <span className="tag">None</span>}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {machine && <MachinePanel key={machine.id} machine={machine} board={board} onChange={refresh} />}
          <Release board={board} onChange={refresh} />
          <section>
            <h2>In production</h2>
            <p className="muted">Drafts by version and what technicians did with them. Corrections added to the test set: <b>{board.corrections}</b>.</p>
            <div className="scroll">
              <table>
                <thead><tr><th>Version</th><th>Drafts</th><th>Approved</th><th>Rejected</th><th>Median draft time</th></tr></thead>
                <tbody>
                  {board.monitoring.map((r) => <tr key={r.version}><td>{r.version}</td><td>{r.drafts}</td><td>{r.approved}</td><td>{r.rejected}</td><td>{r.median_ms} ms</td></tr>)}
                  {!board.monitoring.length && <tr><td colSpan={5}>No drafts yet.</td></tr>}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </main>
  );
}
