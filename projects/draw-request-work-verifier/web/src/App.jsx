import { useEffect, useState } from "react";

const usd = (c) => (c / 100).toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });

async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : `HTTP ${r.status}`);
  return data;
}

function Evidence({ items }) {
  if (!items.length) return <span className="small">no mention</span>;
  return items.map((e, i) => (
    <div key={i} className="small">
      “{e.sentence}” → <b>{e.pct ?? "?"}{e.pct != null && "%"}</b>
      <span className={`tag ${e.by}`} title={e.how}>{e.by === "model" ? e.how : e.by === "rules" ? `rules: ${e.how}` : e.how}</span>
    </div>
  ));
}

function Result({ result, onRelease, released, releaseError }) {
  const [reason, setReason] = useState("");
  const f = result.figures;
  return (
    <div className="card" data-testid="result">
      <div className="row">
        <span className={`badge ${result.decision}`} data-testid="decision">{result.decision}</span>
        <span>Requested <b>{usd(f.requested)}</b> · supported by the field report <b>{usd(f.approved)}</b> · retainage {usd(f.retainage)} · <b>net release {usd(f.net_release)}</b></span>
      </div>
      {result.model_answered.length > 0 && <p className="small">Vague wording was bucketed by: {result.model_answered.join(", ")}. Code did all arithmetic ({result.seconds}s).</p>}
      {result.findings.length > 0 && (
        <ul data-testid="findings">
          {result.findings.map((x, i) => (
            <li key={i}><span className={x.severity}>{x.check}</span> {x.message}</li>
          ))}
        </ul>
      )}
      <table>
        <thead><tr><th>Line</th><th className="n">Drawn</th><th className="n">Claimed</th><th className="n">Verified</th><th className="n">Supported draw</th><th>Evidence from the report</th></tr></thead>
        <tbody>
          {result.lines.map((l) => (
            <tr key={l.id}>
              <td>{l.name}{l.status !== "OK" && <span className="tag">{l.status}</span>}</td>
              <td className="n">{l.prior_pct}%</td><td className="n">{l.claimed_pct}%</td>
              <td className="n">{l.verified_pct == null ? "—" : `${l.verified_pct}%`}</td>
              <td className="n">{usd(l.approved)} <span className="small">of {usd(l.requested)}</span></td>
              <td><Evidence items={l.evidence} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      {released ? (
        <p data-testid="released"><b>Released {usd(released.released)}</b> ({released.action}). Written to the audit log.</p>
      ) : (
        <div style={{ marginTop: 10 }}>
          <div className="row">
            <input type="text" placeholder="Reason (15+ characters; required to override a block or release the claimed amount)" value={reason} onChange={(e) => setReason(e.target.value)} style={{ flex: 1 }} data-testid="reason" />
            <button className="primary" onClick={() => onRelease("verified", reason)} data-testid="release">Release supported amount</button>
            <button onClick={() => onRelease("claimed", reason)} data-testid="release-claimed">Release claimed amount</button>
          </div>
          {releaseError && <p className="err" data-testid="release-error">{releaseError}</p>}
        </div>
      )}
    </div>
  );
}

function EvalPanel({ checks }) {
  const [off, setOff] = useState("");
  const [out, setOut] = useState(null);
  const run = async () => setOut(await api("/api/eval", { disable: off ? [off] : [] }));
  return (
    <div className="card" data-testid="eval">
      <div className="row">
        <button onClick={run} data-testid="run-eval">Run eval</button>
        <label className="small">switch off a check: <select value={off} onChange={(e) => setOff(e.target.value)} data-testid="disable">
          <option value="">none</option>{checks.map((c) => <option key={c}>{c}</option>)}</select></label>
      </div>
      {out && (
        <div data-testid="eval-out">
          <p><span className={`badge ${out.passed ? "APPROVE" : "HOLD"}`}>{out.passed ? "GATE PASSED" : "GATE FAILED"}</span>{" "}
            seeded defects found {Math.round(out.detection * 100)}% · false alarms on the clean draw {out.false_alarms}</p>
          <table>
            <thead><tr><th>Wording class</th><th className="n">Sentences</th><th className="n">Rules correct</th></tr></thead>
            <tbody>{Object.entries(out.reading).map(([k, v]) => <tr key={k}><td>{k}{k === "vague" && <span className="small"> (rules must abstain; model decides)</span>}</td><td className="n">{v.n}</td><td className="n">{v.correct}</td></tr>)}</tbody>
          </table>
          <table>
            <thead><tr><th>Seeded defect</th><th>Where</th><th>Detected</th></tr></thead>
            <tbody>{out.defects.map((d, i) => <tr key={i}><td>{d.check}</td><td>{d.where}</td><td className={d.detected ? "" : "block"}>{d.detected ? "yes" : "MISSED"}</td></tr>)}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function App() {
  const [meta, setMeta] = useState(null);
  const [sid, setSid] = useState(null);
  const [claimed, setClaimed] = useState({});
  const [report, setReport] = useState("");
  const [requestDate, setRequestDate] = useState("");
  const [lien, setLien] = useState(true);
  const [useModel, setUseModel] = useState(true);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [released, setReleased] = useState(null);
  const [error, setError] = useState("");
  const [releaseError, setReleaseError] = useState("");
  const [audit, setAudit] = useState([]);

  const load = (s) => {
    setSid(s.id); setClaimed(s.claimed); setReport(s.report); setRequestDate(s.request_date);
    setLien(s.lien_waiver_signed); setResult(null); setReleased(null); setError(""); setReleaseError("");
  };
  useEffect(() => { api("/api/scenarios").then((m) => { setMeta(m); load(m.scenarios[0]); }).catch((e) => setError(e.message)); }, []);
  const refreshAudit = () => api("/api/audit").then((a) => setAudit(a.audit));
  useEffect(() => { refreshAudit(); }, []);

  const run = async () => {
    setBusy(true); setError(""); setReleased(null); setReleaseError("");
    try { setResult(await api("/api/verify", { claimed, report, request_date: requestDate, lien_waiver_signed: lien, use_model: useModel })); }
    catch (e) { setError(e.message); setResult(null); }
    setBusy(false);
  };
  const release = async (mode, reason) => {
    setReleaseError("");
    try { setReleased(await api("/api/release", { id: result.id, mode, reason })); refreshAudit(); }
    catch (e) { setReleaseError(e.message); }
  };

  if (!meta) return <main>{error ? <p className="err">{error}</p> : "Loading…"}</main>;
  return (
    <main>
      <h1>Draw request work verifier</h1>
      <p className="lead">{meta.loan.name}. A borrower asks for money against work done; the inspector’s field report is free text. Code decides what the report supports and what to release. The model only puts vague wording into a fixed list of percentages{meta.gateway ? "" : " (no model connected: those lines stay for a person)"}.</p>
      <div className="row" data-testid="scenarios">
        {meta.scenarios.map((s) => <button key={s.id} className={sid === s.id ? "on" : ""} onClick={() => load(s)} data-testid={`scn-${s.id}`}>{s.title}</button>)}
      </div>
      <p className="small">{meta.scenarios.find((s) => s.id === sid)?.blurb}</p>
      <div className="grid">
        <div className="card">
          <b>Draw request</b> <span className="small">(edit any percent)</span>
          <table>
            <thead><tr><th>Budget line</th><th className="n">Scheduled</th><th className="n">Drawn</th><th className="n">Claimed %</th></tr></thead>
            <tbody>
              {meta.loan.lines.map((l) => (
                <tr key={l.id}><td>{l.name}</td><td className="n">{usd(l.scheduled)}</td><td className="n">{l.prior_pct}%</td>
                  <td className="n"><input type="number" min="0" max="100" value={claimed[l.id] ?? l.prior_pct} data-testid={`claim-${l.id}`}
                    onChange={(e) => setClaimed({ ...claimed, [l.id]: Number(e.target.value) })} /></td></tr>
              ))}
            </tbody>
          </table>
          <div className="row" style={{ marginTop: 8 }}>
            <label className="small">request date <input type="text" value={requestDate} onChange={(e) => setRequestDate(e.target.value)} style={{ width: 110 }} /></label>
            <label className="small"><input type="checkbox" checked={lien} onChange={(e) => setLien(e.target.checked)} /> lien waiver signed</label>
          </div>
        </div>
        <div className="card">
          <b>Inspector’s field report</b>
          <textarea rows={11} value={report} onChange={(e) => setReport(e.target.value)} data-testid="report" />
          <div className="row" style={{ marginTop: 8 }}>
            <button className="primary" onClick={run} disabled={busy} data-testid="run">{busy ? "Verifying…" : "Verify draw"}</button>
            <label className="small"><input type="checkbox" checked={useModel} onChange={(e) => setUseModel(e.target.checked)} /> let the model bucket vague wording</label>
          </div>
          {error && <p className="err" data-testid="error">{error}</p>}
        </div>
      </div>
      {result && <Result result={result} onRelease={release} released={released} releaseError={releaseError} />}
      <h2>Eval and gate</h2>
      <EvalPanel checks={meta.checks} />
      <h2>Audit log</h2>
      <div className="card" data-testid="audit">
        {audit.length === 0 ? <span className="small">No releases yet.</span> : (
          <table><thead><tr><th>#</th><th>Draw</th><th>Action</th><th className="n">Amount</th><th>Reason</th><th>At (UTC)</th></tr></thead>
            <tbody>{audit.map((a) => <tr key={a.seq}><td>{a.seq}</td><td>{a.draw_id}</td><td>{a.action}</td><td className="n">{usd(a.amount)}</td><td>{a.reason || "—"}</td><td>{a.at}</td></tr>)}</tbody></table>
        )}
      </div>
      <p className="small">Synthetic data only. The ledger is a SQL schema in memory; amounts are integer cents.</p>
      <p className="small free-model-note" style={{ fontSize: 12, textAlign: "center", marginTop: 24 }}>AI answers in this demo are backed by limited free models: a free hosted tier first, then a small CPU model on a shared demo server. When they are busy, the page shows its built-in answer instead.</p>
    </main>
  );
}
