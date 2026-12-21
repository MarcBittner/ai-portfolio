import { useEffect, useState } from "react";
import type { AskResult, Catalog, EvalReport, Row, Standard } from "./types";

const TRY = [
  "Which region has the highest revenue?",
  "Gross margin by category",
  "Compare revenue Q2 vs Q3 by region",
  "Units sold per channel in Q3",
  "Why did customer churn rise?",
];

const get = <T,>(u: string) => fetch(u).then((r) => r.json() as Promise<T>);

function Bars({ rows }: { rows: Row[] }) {
  const keys = Object.keys(rows[0] ?? {}).filter((k) => k !== "value" && typeof rows[0][k] === "string");
  const max = Math.max(...rows.map((r) => Math.abs(Number(r.value))), 1);
  return (
    <div className="bars" data-testid="chart">
      {rows.slice(0, 12).map((r, i) => (
        <div className="bar" key={i}>
          <span className="blabel">{keys.map((k) => r[k]).join(" / ") || "all"}</span>
          <span className="btrack"><span className="bfill" style={{ width: `${(Math.abs(Number(r.value)) / max) * 100}%` }} /></span>
          <span className="bval">{Number(r.value).toLocaleString(undefined, { maximumFractionDigits: 1 })}</span>
        </div>
      ))}
    </div>
  );
}

function Ask({ modelOk }: { modelOk: boolean }) {
  const [q, setQ] = useState(TRY[0]);
  const [useModel, setUseModel] = useState(false);
  const [res, setRes] = useState<AskResult | null>(null);
  const [busy, setBusy] = useState(false);
  const go = async (text: string) => {
    setQ(text);
    setBusy(true);
    const r = await fetch("/api/ask", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ question: text, use_model: useModel }) });
    setRes(r.ok ? await r.json() : null);
    setBusy(false);
  };
  return (
    <section>
      <p className="lead">Ask a business question. The agent plans one tool call, the semantic layer compiles it to SQL, and standards checks run on the answer.</p>
      <div className="chips">{TRY.map((t) => <button key={t} className="chip" onClick={() => go(t)}>{t}</button>)}</div>
      <form onSubmit={(e) => { e.preventDefault(); go(q); }} className="askrow">
        <input value={q} onChange={(e) => setQ(e.target.value)} aria-label="question" />
        <button type="submit" disabled={busy}>{busy ? "Working" : "Ask"}</button>
      </form>
      <label className="small"><input type="checkbox" checked={useModel} disabled={!modelOk} onChange={(e) => setUseModel(e.target.checked)} /> Let a model plan the call{modelOk ? "" : " (no model is reachable from this host; the rule planner answers)"}</label>
      {res && (
        <div className="result" data-testid="result">
          <h3>Answer</h3>
          <p className={res.refused ? "answer refused" : "answer"}>{res.answer}</p>
          <p className="small">Planner: <b>{res.planner}</b>{res.planner === "model" ? ` (tier ${res.tier})` : ""}. {res.note}</p>
          {res.rows.length > 0 && <Bars rows={res.rows} />}
          <h3>Agent trace</h3>
          <ol className="trace">
            {res.trace.map((s, i) => (
              <li key={i}><b>{s.step === "plan" ? "plan" : `tool: ${s.tool}`}</b> <span className="small">{s.ms} ms</span>
                {s.plan && <pre>{JSON.stringify(s.plan)}</pre>}
                {s.sql && <pre>{s.sql}</pre>}</li>
            ))}
          </ol>
          <h3>Standards checks</h3>
          <ul className="checks">{res.checks.map((c) => <li key={c.id} className={c.ok ? "ok" : "bad"}>{c.ok ? "pass" : "FAIL"} · {c.text}</li>)}</ul>
        </div>
      )}
    </section>
  );
}

function Layer() {
  const [c, setC] = useState<Catalog | null>(null);
  useEffect(() => { get<Catalog>("/api/catalog").then(setC); }, []);
  if (!c) return <p>Loading</p>;
  return (
    <section>
      <p className="lead">Everything the agent can touch. Metrics are defined once, here; the agent can name them but never redefine them.</p>
      <table><thead><tr><th>Metric</th><th>Definition</th><th>Meaning</th></tr></thead>
        <tbody>{c.metrics.map((m) => <tr key={m.name}><td><b>{m.name}</b></td><td><code>{m.sql}</code></td><td>{m.description}</td></tr>)}</tbody></table>
      <table><thead><tr><th>Dimension</th><th>Values</th></tr></thead>
        <tbody>{c.dimensions.map((d) => <tr key={d.name}><td><b>{d.name}</b></td><td>{d.values.join(", ")}</td></tr>)}</tbody></table>
    </section>
  );
}

function Evals() {
  const [r, setR] = useState<EvalReport | null>(null);
  const run = () => get<EvalReport>("/api/eval").then(setR);
  return (
    <section>
      <p className="lead">Labelled questions with expected answers computed by a separate query. Four of them are out-of-scope and must be refused. The gate blocks a release below 90%.</p>
      <button onClick={run}>Run the evaluation</button>
      {r && (
        <div data-testid="eval">
          <p className={r.gate_ok ? "ok big" : "bad big"}>{r.passed}/{r.total} passed ({Math.round(r.rate * 100)}%) · gate {Math.round(r.gate * 100)}% {r.gate_ok ? "met" : "NOT met"}</p>
          <table><thead><tr><th></th><th>Question</th><th>Result</th></tr></thead>
            <tbody>{r.cases.map((c) => <tr key={c.q}><td className={c.ok ? "ok" : "bad"}>{c.ok ? "pass" : "FAIL"}</td><td>{c.q}</td><td className="small">{c.why}</td></tr>)}</tbody></table>
        </div>
      )}
    </section>
  );
}

function Standards({ items }: { items: Standard[] }) {
  return (
    <section>
      <p className="lead">The engineering standards a pod follows on this system. Each one is enforced in code or in CI, not in a document nobody reads.</p>
      <table><thead><tr><th>Standard</th><th>How it is enforced</th></tr></thead>
        <tbody>{items.map((s) => <tr key={s.id}><td><b>{s.rule}</b></td><td>{s.how}</td></tr>)}</tbody></table>
    </section>
  );
}

export default function App() {
  const [tab, setTab] = useState("ask");
  const [std, setStd] = useState<Standard[]>([]);
  const [modelOk, setModelOk] = useState(false);
  useEffect(() => { get<{ standards: Standard[]; model_available: boolean }>("/api/standards").then((d) => { setStd(d.standards); setModelOk(d.model_available); }); }, []);
  const tabs: [string, string][] = [["ask", "1 Ask"], ["layer", "2 Semantic layer"], ["evals", "3 Evaluation"], ["std", "4 Standards"]];
  return (
    <main>
      <h1>Agentic semantic-layer analyst</h1>
      <p className="sub">An AI analytics agent for enterprise data: tool calls through a governed semantic layer, an evaluation gate, and standards a team can follow. All data is made up.</p>
      <nav>{tabs.map(([k, l]) => <button key={k} className={tab === k ? "tab on" : "tab"} onClick={() => setTab(k)}>{l}</button>)}</nav>
      {tab === "ask" && <Ask modelOk={modelOk} />}
      {tab === "layer" && <Layer />}
      {tab === "evals" && <Evals />}
      {tab === "std" && <Standards items={std} />}
    </main>
  );
}
