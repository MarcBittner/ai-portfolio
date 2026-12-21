import { useEffect, useState } from "react";
import { api, Ops } from "./api";

export function OpsView() {
  const [ops, setOps] = useState<Ops | null>(null);
  const refresh = () => api.ops().then(setOps);
  useEffect(() => { refresh(); }, []);
  if (!ops) return <p>Loading…</p>;
  return (
    <section>
      <p className="hint">
        Every request gets an id, a latency and a status, counted by route. The same numbers are served to a scraper at{" "}
        <a href="/metrics" target="_blank" rel="noreferrer">/metrics</a>; <code>/health</code> and <code>/ready</code> are the probes.
        Use the other tabs, then press refresh to see your own requests here.
      </p>
      <div className="row stats">
        <div><b>{ops.requests}</b><span>requests</span></div>
        <div><b>{ops.server_errors}</b><span>5xx</span></div>
        <div><b>{ops.client_errors}</b><span>4xx</span></div>
        <div><b>{ops.mean_ms} ms</b><span>mean latency</span></div>
        <div><b>{ops.build}</b><span>build</span></div>
      </div>
      <h3>Delivery pipeline</h3>
      <ol className="pipe">
        {ops.pipeline.map((s) => (
          <li key={s.name}><b>{s.name}</b><span>{s.tool}</span><em>gate: {s.gate}</em></li>
        ))}
      </ol>
      <h3>Recent requests <button className="ghost" onClick={refresh}>Refresh</button></h3>
      <table className="log"><thead><tr><th>id</th><th>method</th><th>route</th><th>status</th><th>ms</th></tr></thead>
        <tbody>
          {ops.recent.map((r, i) => (
            <tr key={r.id + i} className={r.status >= 500 ? "bad" : r.status >= 400 ? "warn" : ""}>
              <td>{r.id}</td><td>{r.method}</td><td>{r.route}</td><td>{r.status}</td><td>{r.ms}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
