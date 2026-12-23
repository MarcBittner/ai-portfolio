import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import { StoreDetail } from "./StoreDetail";
import type { Fleet, Upload } from "./types";
import { percent, totals } from "./view";

export function App() {
  const [fleet, setFleet] = useState<Fleet>();
  const [selected, setSelected] = useState("airport");
  const [version, setVersion] = useState(0);
  const [upload, setUpload] = useState<Upload>();
  const [error, setError] = useState("");

  const load = useCallback(
    () => call<Fleet>("/api/fleet").then((f) => { setFleet(f); setError(""); }, (e) => setError(e.message)), []);
  useEffect(() => { load(); }, [load]);

  const act = async (path: string) => {
    try {
      const result = await call<Upload>(path, undefined, "POST");
      setUpload(path === "/api/replay" ? result : undefined);
      await load();
      setVersion((v) => v + 1);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  if (!fleet) return <main>{error ? <p role="alert">{error}</p> : <p>Loading the shift…</p>}</main>;
  const t = totals(fleet.stores);
  return (
    <main>
      <header>
        <h1>Fry station operations</h1>
        <p>Which robot fry stations are cooking, which are stopped, and which have gone quiet. Today, {fleet.shift.from} to {fleet.shift.to}. Sample data.</p>
        <div className="buttons">
          <button onClick={() => act("/api/replay")}>Upload buffered readings</button>
          <button className="plain" onClick={() => act("/api/reset")}>Reset sample shift</button>
        </div>
      </header>
      {error && <p role="alert">{error}</p>}
      <dl className="tiles">
        <div><dt>Uptime while reporting</dt><dd>{percent(t.uptime)}</dd></div>
        <div><dt>Baskets cooked</dt><dd>{t.baskets}</dd></div>
        <div><dt>Lifted late</dt><dd>{t.late}</dd></div>
        <div><dt>Minutes with no signal</dt><dd>{t.silent}</dd></div>
      </dl>
      {upload && (
        <p role="status">
          Gateway upload: {upload.accepted} accepted, {upload.duplicates} already held, {upload.rejected} rejected.
        </p>
      )}
      <section className="card">
        <h2>Stores, worst first</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Store</th><th>Status</th><th>Uptime</th><th>Fault min</th><th>No signal min</th><th>Baskets / forecast</th><th>Late</th></tr></thead>
            <tbody>
              {fleet.stores.map((s) => (
                <tr key={s.id} className={s.id === selected ? "selected" : ""}>
                  <td><button className="link" onClick={() => setSelected(s.id)}>{s.name}</button></td>
                  <td><span className={`pill ${s.status.split(" ")[0].toLowerCase()}`}>{s.status}</span></td>
                  <td>{percent(s.uptime)}</td><td>{s.fault_minutes}</td><td>{s.silent_minutes}</td>
                  <td>{s.baskets} / {s.forecast}</td><td>{s.late}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <StoreDetail id={selected} version={version} shift={fleet.shift} />
      <section className="card">
        <h2>Data pipeline</h2>
        <p>{fleet.pipeline.accepted} readings stored, {fleet.pipeline.duplicates} resends ignored, {fleet.pipeline.rejected} rejected.</p>
        {fleet.rejects.length > 0 && (
          <ul>{fleet.rejects.map((r) => <li key={r.id}><code>{r.message_id}</code> {r.reason}</li>)}</ul>
        )}
      </section>
    </main>
  );
}
