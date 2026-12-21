import React, { useCallback, useEffect, useRef, useState } from "react";

const TENANTS = [
  { key: "demo-key-alpha", name: "tenant-alpha" },
  { key: "demo-key-beta", name: "tenant-beta" },
];
const FIELDS = [["mol_weight", 310], ["logp", 2.1], ["hbd", 2], ["hba", 5], ["tpsa", 70]];

async function call(key, method, path, body, extra = {}) {
  const r = await fetch(path, { method, headers: { "X-API-Key": key, ...(body ? { "Content-Type": "application/json" } : {}), ...extra }, body: body ? JSON.stringify(body) : undefined });
  const data = await r.json().catch(() => null);
  return { status: r.status, data, deprecation: r.headers.get("Deprecation") };
}

const fmtErr = (r) => (r.data?.error?.message ? r.data.error.message : r.data?.detail ? JSON.stringify(r.data.detail.map((d) => `${d.loc.slice(1).join(".")}: ${d.msg}`)) : "error");

export default function App() {
  const [tenant, setTenant] = useState(TENANTS[0]);
  const [vals, setVals] = useState(Object.fromEntries(FIELDS));
  const [pred, setPred] = useState(null);
  const [usage, setUsage] = useState(null);
  const [job, setJob] = useState(null);
  const [lastJob, setLastJob] = useState({});
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState(null);
  const poll = useRef(null);

  const refreshUsage = useCallback(async () => {
    const r = await call(tenant.key, "GET", "/v2/usage");
    if (r.status === 200) setUsage(r.data);
  }, [tenant]);

  useEffect(() => {
    setPred(null); setJob(null); setNote(null);
    refreshUsage();
    return () => clearInterval(poll.current);
  }, [tenant, refreshUsage]);

  const descriptors = () => Object.fromEntries(FIELDS.map(([k]) => [k, Number(vals[k])]));

  async function predict(v) {
    const body = v === 1 ? descriptors() : { sample_id: "manual-1", descriptors: descriptors() };
    const r = await call(tenant.key, "POST", `/v${v}/predict`, body);
    setPred({ v, status: r.status, data: r.data, deprecation: r.deprecation, err: r.status >= 400 ? fmtErr(r) : null });
    refreshUsage();
  }

  function watch(id) {
    clearInterval(poll.current);
    poll.current = setInterval(async () => {
      const r = await call(tenant.key, "GET", `/v2/jobs/${id}`);
      if (r.status !== 200) return;
      setJob(r.data);
      if (r.data.state === "done" || r.data.state === "partial") { clearInterval(poll.current); setBusy(false); refreshUsage(); }
    }, 300);
  }

  async function runSample() {
    setBusy(true); setNote(null); setJob(null);
    const rows = (await (await fetch("/api/sample-batch")).json()).rows;
    const r = await call(tenant.key, "POST", "/v2/jobs", { rows }, { "Idempotency-Key": `ui-${Date.now()}` });
    if (r.status !== 202) { setNote(`Submit refused: HTTP ${r.status} ${fmtErr(r)}`); setBusy(false); return; }
    setLastJob((m) => ({ ...m, [tenant.name]: r.data.id }));
    setJob({ ...r.data, rows: [] });
    watch(r.data.id);
  }

  async function retry() {
    setBusy(true);
    const r = await call(tenant.key, "POST", `/v2/jobs/${job.id}/retry-failed`);
    setNote(`Re-queued ${r.data.requeued} failed rows.`);
    watch(job.id);
  }

  async function crossTenant() {
    const other = TENANTS.find((t) => t.name !== tenant.name);
    const id = lastJob[other.name];
    if (!id) { setNote(`Run the sample batch as ${other.name} first, so there is a job to try to read.`); return; }
    const r = await call(tenant.key, "GET", `/v2/jobs/${id}`);
    setNote(`${tenant.name} reading ${other.name}'s job ${id}: HTTP ${r.status} ${r.data?.error?.message ?? ""}`);
  }

  const pct = job && job.total ? Math.round(((job.done + job.failed) / job.total) * 100) : 0;

  return (
    <main>
      <h1>Model serving desk</h1>
      <p className="lead">A versioned prediction API, a retrying batch queue and per-tenant usage, around one small synthetic model.</p>

      <div className="card row">
        <b>Tenant</b>
        {TENANTS.map((t) => <button key={t.key} className={t.key === tenant.key ? "on" : ""} onClick={() => setTenant(t)}>{t.name}</button>)}
        <span className="small">sent as X-API-Key: <code>{tenant.key}</code></span>
        <button onClick={crossTenant}>Try the other tenant's last job</button>
      </div>
      {note && <div className="card" role="status">{note}</div>}

      <div className="grid">
        <div className="card">
          <h2>1 · Single prediction</h2>
          <div className="row">
            {FIELDS.map(([k]) => (
              <label key={k} className="small">{k}<br /><input type="number" step="any" value={vals[k]} onChange={(e) => setVals({ ...vals, [k]: e.target.value })} /></label>
            ))}
          </div>
          <div className="row" style={{ marginTop: 10 }}>
            <button className="primary" onClick={() => predict(2)}>Predict (v2)</button>
            <button onClick={() => predict(1)}>Predict (v1)</button>
          </div>
          {pred && (
            <div style={{ marginTop: 10 }} data-testid="pred">
              <b>v{pred.v} → HTTP {pred.status}</b>
              {pred.err ? <div className="err">{pred.err}</div> : <pre>{JSON.stringify(pred.data, null, 1)}</pre>}
              {pred.deprecation && <div className="warn">Response header Deprecation: true (v1 is deprecated, use v2)</div>}
            </div>
          )}
        </div>

        <div className="card">
          <h2>Usage · {tenant.name}</h2>
          {usage && (
            <table data-testid="usage"><tbody>
              <tr><td>Requests</td><td className="n">{usage.requests}</td></tr>
              <tr><td>Rows served</td><td className="n">{usage.rows}</td></tr>
              <tr><td>Row errors</td><td className="n">{usage.errors}</td></tr>
              <tr><td>By model version</td><td className="n">{Object.entries(usage.by_version).map(([v, n]) => `v${v}: ${n}`).join(", ") || "none"}</td></tr>
              <tr><td>Quota left</td><td className="n">{usage.rows_remaining} of {usage.row_quota}</td></tr>
            </tbody></table>
          )}
        </div>
      </div>

      <div className="card">
        <h2>2 · Batch job</h2>
        <div className="row">
          <button className="primary" disabled={busy} onClick={runSample}>Run sample batch (29 rows)</button>
          <button disabled={busy || !job || !job.failed} onClick={retry}>Retry failed rows</button>
          {job && <span>State: <b data-testid="state">{job.state}</b> · run {job.runs || 1}</span>}
        </div>
        {job && (
          <>
            <div style={{ background: "#e6e9ee", borderRadius: 6, height: 12, margin: "10px 0" }}><div style={{ width: `${pct}%`, height: 12, borderRadius: 6, background: "var(--accent)" }} /></div>
            <div className="small">{job.done} served · {job.failed} failed · {job.pending} pending · {job.retries_used || 0} retries used</div>
            {job.rows?.length > 0 && (
              <table style={{ marginTop: 8 }}>
                <thead><tr><th>Sample</th><th>Status</th><th className="n">Attempts</th><th className="n">logS</th><th>Interval</th><th>Error</th></tr></thead>
                <tbody>
                  {job.rows.filter((r) => r.status !== "ok" || r.attempts > 1).concat(job.rows.filter((r) => r.status === "ok" && r.attempts <= 1).slice(0, 4)).map((r) => (
                    <tr key={r.sample_id}>
                      <td>{r.sample_id}</td>
                      <td className={r.status === "failed" ? "block" : ""}>{r.status}</td>
                      <td className="n">{r.attempts}</td>
                      <td className="n">{r.result?.log_s ?? ""}</td>
                      <td>{r.result ? `${r.result.interval.low} to ${r.result.interval.high}` : ""}</td>
                      <td className="small">{r.error ?? ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <p className="small">Showing every retried or failed row plus the first 4 clean ones.</p>
          </>
        )}
      </div>
    </main>
  );
}
