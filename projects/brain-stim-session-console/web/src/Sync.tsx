import { useEffect, useState } from "react";
import { call, type SyncView } from "./api";

export function Sync({ ws, changed }: { ws: string; changed: () => void }) {
  const [view, setView] = useState<SyncView | null>(null);
  const [error, setError] = useState("");
  const load = (request: Promise<SyncView>) =>
    request.then((v) => { setView(v); setError(""); changed(); }).catch((e: Error) => setError(e.message));
  useEffect(() => { load(call<SyncView>(ws, "/api/sync")); }, [ws]);
  if (!view) return <p>{error || "Loading…"}</p>;
  return (
    <section>
      <div className="bar card">
        <strong>Clinic internet: {view.online ? "on" : "off"}</strong>
        <button onClick={() => load(call(ws, "/api/sync/online", { online: !view.online }))}>Turn internet {view.online ? "off" : "on"}</button>
        <span className="muted">{view.online ? "Records upload as soon as they are sealed." : "Records wait on the device, encrypted."}</span>
      </div>
      {error && <p className="alert">{error}</p>}
      <div className="card scroll">
        <h2>Records on the device</h2>
        {view.records.length === 0 ? <p className="muted">No sessions recorded yet. Run one on Treatment.</p> : (
          <table>
            <thead><tr><th>Record</th><th>What leaves the device</th><th>Size</th><th>State</th><th>Test the cloud</th></tr></thead>
            <tbody>
              {view.records.map((r) => (
                <tr key={r.id}>
                  <td><code>{r.id.slice(0, 8)}</code></td><td><code>{r.preview}…</code></td><td>{r.bytes} B</td>
                  <td>{r.sent ? "uploaded" : "waiting"}</td>
                  <td>
                    <button disabled={!r.sent} onClick={() => load(call(ws, `/api/sync/${r.id}/resend`, undefined, "POST"))}>Send again</button>{" "}
                    <button disabled={!r.sent} onClick={() => load(call(ws, `/api/sync/${r.id}/tamper`, undefined, "POST"))}>Send tampered copy</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      <div className="card scroll">
        <h2>Audit trail</h2>
        {view.audit.length === 0 ? <p className="muted">Nothing yet.</p> : (
          <table><tbody>{view.audit.map((a, i) => <tr key={i} className={a.event === "rejected" ? "bad" : ""}><td><code>{a.at} UTC</code></td><td>{a.event}</td><td>{a.detail}</td></tr>)}</tbody></table>
        )}
      </div>
    </section>
  );
}
