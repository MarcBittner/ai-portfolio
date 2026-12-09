import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

const get = (url) => fetch(url).then((r) => r.json());
const post = (url, body) =>
  fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) })
    .then(async (r) => (r.ok ? r.json() : Promise.reject(await r.json())));
const fmt = (n) => Math.round(n).toLocaleString("en-US");
const QUESTION = "How much did we spend on social ads in the last 7 days?";

function Chart({ chart, flagged }) {
  const max = Math.max(...chart.values, ...chart.usual) * 1.05 || 1;
  const pts = (v) => v.map((y, i) => `${(i / (v.length - 1)) * 196 + 2},${76 - (y / max) * 72}`).join(" ");
  const last = chart.values[chart.values.length - 1];
  return (
    <div>
      <div className={flagged ? "fail" : ""}>{chart.label}: {fmt(last)} <span className="label">usual {fmt(chart.usual[chart.usual.length - 1])}</span></div>
      <svg viewBox="0 0 200 80" preserveAspectRatio="none" role="img" aria-label={chart.label}>
        <polyline points={pts(chart.usual)} fill="none" stroke="#9aa5b5" strokeDasharray="4 3" />
        <polyline points={pts(chart.values)} fill="none" stroke={flagged ? "#b3261e" : "#2457d6"} strokeWidth="1.8" />
      </svg>
    </div>
  );
}

function Notes({ tenant }) {
  const [note, setNote] = useState(null);
  const [busy, setBusy] = useState("");
  const write = (audience) => {
    setBusy(audience);
    post("/api/note", { ...tenant, audience })
      .then(setNote, (e) => setNote({ text: e.error, label: "" }))
      .finally(() => setBusy(""));
  };
  return (
    <section data-testid="notes">
      <h2>Let the model write it up</h2>
      <div className="row">
        <button onClick={() => write("client")} disabled={!!busy}>Draft client note</button>
        <button onClick={() => write("engineer")} disabled={!!busy}>Draft engineer note</button>
        {busy && <span className="label">Asking the model…</span>}
      </div>
      {note && !busy && (<><div className="note" data-testid="note">{note.text}</div><div className="label" data-testid="note-label">{note.label}</div>
        {note.rejected && <details><summary className="label">Rejected model draft</summary><div className="note">{note.rejected}</div></details>}</>)}
    </section>
  );
}

function Ask({ tenant }) {
  const [q, setQ] = useState(QUESTION);
  const [a, setA] = useState(null);
  const [busy, setBusy] = useState(false);
  const send = (e) => {
    e.preventDefault();
    setBusy(true);
    post("/api/ask", { ...tenant, question: q })
      .then(setA, (err) => setA({ refused: err.error }))
      .finally(() => setBusy(false));
  };
  return (
    <section data-testid="ask">
      <h2>Ask this client's data</h2>
      <form className="row" onSubmit={send}>
        <input value={q} onChange={(e) => setQ(e.target.value)} aria-label="question" />
        <button disabled={busy}>{busy ? "Asking…" : "Ask"}</button>
      </form>
      {a && !busy && (
        <div data-testid="answer">
          {a.refused ? <p>{a.refused}</p> : (
            <p><strong>{fmt(a.value)}</strong> <code>{a.query.metric} · {a.query.source || "all sources"} · last {a.query.days} day(s)</code></p>
          )}
          {a.warning && <p className="fail">{a.warning}</p>}
          <div className="label">{a.label}</div>
        </div>
      )}
    </section>
  );
}

function Evaluation() {
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = () => { setBusy(true); get("/api/eval").then(setData).finally(() => setBusy(false)); };
  return (
    <section data-testid="eval">
      <h2>How often is the verdict right?</h2>
      {!data && <button onClick={load} disabled={busy}>{busy ? "Running…" : "Run the evaluation"}</button>}
      {data && (
        <>
          <table><thead><tr><th>Case</th><th>Runs</th><th>This system</th><th>“A metric moved” alert</th></tr></thead>
            <tbody>{data.rows.map((r) => (<tr key={r.scenario}><td>{r.title}</td><td>{r.n}</td><td>{(r.accuracy * 100).toFixed(1)}%</td><td>{(r.baseline * 100).toFixed(1)}%</td></tr>))}</tbody></table>
          <p data-testid="gate" className={data.passed ? "pass" : "fail"}>Release gate (every case at least {data.gate * 100}%): {data.passed ? "PASS" : "FAIL"}</p>
          <p className="label">Synthetic data with one planted problem per run. It measures the rules against these cases, not real traffic. The model plays no part in the verdict.</p>
        </>
      )}
    </section>
  );
}

function App() {
  const [opts, setOpts] = useState(null);
  const [client, setClient] = useState("northwind");
  const [scenario, setScenario] = useState("units");
  const [loaded, setData] = useState(null);
  const key = client + scenario;
  const data = loaded && loaded.key === key ? loaded : null;
  const [decision, setDecision] = useState(null);
  const [all, setAll] = useState(false);
  useEffect(() => { get("/api/options").then(setOpts); }, []);
  useEffect(() => {
    let live = true;
    setDecision(null);
    get(`/api/run?client=${client}&scenario=${scenario}`).then((d) => live && setData({ ...d, key }));
    return () => { live = false; };
  }, [client, scenario]);
  if (!opts) return <main>Loading…</main>;
  const tenant = { client, scenario };
  const shown = data ? data.tests.filter((t) => all || !t.passed) : [];
  return (
    <main>
      <h1>Is this number real?</h1>
      <p className="sub">Checks a client's marketing data each morning, before the report goes out. Synthetic data, fictional clients.</p>
      <div className="row">
        <select value={client} onChange={(e) => setClient(e.target.value)} aria-label="client">
          {Object.entries(opts.clients).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        {Object.entries(opts.scenarios).map(([k, v], i) => (
          <button key={k} data-scenario={k} className={k === scenario ? "on" : ""} onClick={() => setScenario(k)}>{i + 1}. {v}</button>
        ))}
      </div>
      {!data ? <section>Running data tests…</section> : (
        <div key={client + scenario}>
          <section className={"verdict " + data.verdict} data-testid="verdict">
            <h2>{data.headline}</h2>
            <p>Why: {data.cause}.</p>
            <p>Proposed: {data.action}.</p>
            <div className="row">
              <button className="primary" disabled={!!decision} onClick={() => post("/api/decide", { ...tenant, decision: "approve" }).then(setDecision)}>Approve</button>
              <button disabled={!!decision} onClick={() => post("/api/decide", { ...tenant, decision: "reject" }).then(setDecision)}>Reject</button>
              {decision && <span className="label" data-testid="decision">{decision.decision === "approve" ? "Approved" : "Rejected"} at {decision.at}: {decision.effect}. Logged.</span>}
            </div>
          </section>
          <section>
            <h2>This morning's run</h2>
            <div className="row graph">{data.graph.map((g) => <span key={g.task} className={g.state}>{g.task}: {g.state.replaceAll("_", " ")}</span>)}</div>
          </section>
          <section>
            <h2>Last 21 days <span className="label">dashed line is the usual for that weekday</span></h2>
            <div className="charts">{data.charts.map((c) => <Chart key={c.metric} chart={c} flagged={data.anomalies.find((a) => a.metric === c.metric).flagged} />)}</div>
          </section>
          <section data-testid="tests">
            <h2>Data tests: {data.tests.filter((t) => t.passed).length} of {data.tests.length} pass</h2>
            <button onClick={() => setAll(!all)}>{all ? "Show failures only" : "Show all tests and their SQL"}</button>
            {shown.length > 0 && (
              <table><thead><tr><th>Source</th><th>Test</th><th>Result</th></tr></thead>
                <tbody>{shown.map((t) => (
                  <tr key={t.id}><td>{opts.sources[t.source]}</td><td>{t.title}<br /><code>{t.sql}</code></td>
                    <td className={t.passed ? "pass" : "fail"}>{t.passed ? "pass" : "FAIL"} · {t.value} {t.unit}</td></tr>
                ))}</tbody></table>
            )}
          </section>
          <section data-testid="forecast">
            <h2>What bad data would do to the next 14 days</h2>
            <table><thead><tr><th>Forecast</th><th>If today is trusted</th><th>With failed sources set aside</th></tr></thead>
              <tbody>{data.forecast.map((f) => (<tr key={f.metric}><td>{f.label}</td><td className={f.trusting_all !== f.excluding_held ? "fail" : ""}>{fmt(f.trusting_all)}</td><td>{fmt(f.excluding_held)}</td></tr>))}</tbody></table>
          </section>
          <Notes tenant={tenant} />
          <Ask tenant={tenant} />
          <section>
            <h2>Delivery promise, last 56 days: data loaded by 07:00 on 95% of days</h2>
            <table><thead><tr><th>Source</th><th>On time</th><th>Late days</th><th>Error budget left</th></tr></thead>
              <tbody>{data.slo.map((s) => (<tr key={s.source}><td>{s.label}</td><td>{(s.on_time * 100).toFixed(1)}%</td><td>{s.late_days}</td><td className={s.budget_left < 0 ? "fail" : ""}>{Math.round(s.budget_left * 100)}%</td></tr>))}</tbody></table>
          </section>
        </div>
      )}
      <Evaluation />
      <p className="label">How it works: <a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/campaign-data-health#technical-details">README, technical details</a>.</p>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
