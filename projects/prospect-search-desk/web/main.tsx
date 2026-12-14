import { useCallback, useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";

interface Contact { id: number; name: string; title: string; seniority: string; company: string; industry: string; size: string; state: string; email: string; verifiedDaysAgo: number }
interface Result { total: number; rows: Contact[]; facets: Record<string, Record<string, number>>; ms: number }
interface Asked { filter: Record<string, unknown>; by: string; label: string; note?: string; result: Result }
interface Match { contact: Contact | null; confidence: number; reason: string; alternatives: number }

async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json();
  if (!r.ok) throw new Error(d.error ?? r.statusText);
  return d;
}

const EXAMPLES = [
  "VPs of sales at fintech companies in New York with a verified email",
  "engineering managers at enterprise healthcare companies",
  "C-level leaders at small logistics companies verified in the last 30 days",
];

function Table({ rows }: { rows: Contact[] }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Name</th><th>Title</th><th>Company</th><th>Industry</th><th>State</th><th>Email</th><th>Verified</th></tr></thead>
        <tbody>
          {rows.map((c) => (
            <tr key={c.id}>
              <td>{c.name}</td><td>{c.title}</td><td>{c.company}</td><td>{c.industry}</td><td>{c.state}</td>
              <td><span className={`badge ${c.email}`}>{c.email}</span></td><td>{c.verifiedDaysAgo}d ago</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Search() {
  const [q, setQ] = useState(EXAMPLES[0]!);
  const [asked, setAsked] = useState<Asked | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const run = useCallback(async (text: string) => {
    setBusy(true); setErr("");
    try { setAsked(await post<Asked>("/api/ask", { q: text })); } catch (e) { setErr(String(e)); }
    setBusy(false);
  }, []);
  useEffect(() => { void run(EXAMPLES[0]!); }, [run]);
  return (
    <section>
      <h2>1 · Ask for buyers in plain words</h2>
      <div className="row">
        <input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && run(q)} aria-label="query" />
        <button disabled={busy} onClick={() => run(q)}>Search</button>
      </div>
      <div className="row">{EXAMPLES.map((x) => <button key={x} className="ghost" onClick={() => { setQ(x); void run(x); }}>{x}</button>)}</div>
      {err && <p className="out bad">{err}</p>}
      {asked && (
        <>
          <div className="out">
            <b>Filter built by {asked.by === "model" ? `the model (${asked.label})` : "the rule parser"}</b>, checked against the JSON schema before it runs
            {asked.note && <span className="muted"> · {asked.note}</span>}
            <pre>{JSON.stringify(asked.filter)}</pre>
          </div>
          <p><b>{asked.result.total.toLocaleString()}</b> contacts in {asked.result.ms} ms (150,000 indexed). Showing {asked.result.rows.length}.</p>
          <Table rows={asked.result.rows} />
          <div className="row">
            {["industry", "state", "seniority"].map((k) => (
              <span key={k} className="muted"><b>{k}</b>: {Object.entries(asked.result.facets[k] ?? {}).sort((a, b) => b[1] - a[1]).slice(0, 4).map(([n, c]) => `${n} ${c}`).join(", ")}</span>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

const PROFILES = [
  { name: "Ada Alvarez", company: "Northworks 0", headline: "Director of Sales" },
  { name: "Ben Chen", company: "Cedarworks 748", headline: "Director of Engineering" },
  { name: "Zed Nobody", company: "Nowhere Inc", headline: "Consultant" },
];

function Extension() {
  const [i, setI] = useState(0);
  const p = PROFILES[i]!;
  const [m, setM] = useState<Match | null>(null);
  useEffect(() => { setM(null); void post<Match>("/api/match", { name: p.name, company: p.company }).then(setM); }, [p.name, p.company]);
  return (
    <section>
      <h2>2 · Chrome extension side panel</h2>
      <p className="muted">The extension in <code>extension/</code> does this on a real profile page: it reads the name and company, calls <code>/api/match</code> and renders the panel below. Pick a profile to see what it shows.</p>
      <div className="row">{PROFILES.map((x, j) => <button key={x.name} className={j === i ? "" : "ghost"} onClick={() => setI(j)}>{x.name}</button>)}</div>
      <div className="split">
        <div className="page"><b>{p.name}</b><br />{p.headline}<br /><span className="muted">{p.company}</span></div>
        <div className="panel">
          {!m ? "Matching..." : m.contact ? (
            <>
              <b>{m.contact.name}</b> · {m.contact.title}<br />{m.contact.company} · {m.contact.industry} · {m.contact.state}<br />
              Email <span className={`badge ${m.contact.email}`}>{m.contact.email}</span> · verified {m.contact.verifiedDaysAgo}d ago<br />
              Confidence <b>{m.confidence}</b><br /><span className="muted">{m.reason}</span>
            </>
          ) : <><b>No match</b><br /><span className="muted">{m.reason}</span></>}
        </div>
      </div>
    </section>
  );
}

function Load() {
  const [n, setN] = useState(100);
  const [r, setR] = useState<Record<string, number> | null>(null);
  const [busy, setBusy] = useState(false);
  const label = useMemo(() => `${n} concurrent searchers x 3 queries`, [n]);
  return (
    <section>
      <h2>3 · Concurrency check</h2>
      <p className="muted">Runs {label} against the same index on the server and reports latency percentiles.</p>
      <div className="row">
        <input type="number" min={1} max={100} value={n} onChange={(e) => setN(Number(e.target.value))} style={{ maxWidth: 100, flex: "none" }} aria-label="concurrent" />
        <button disabled={busy} onClick={async () => { setBusy(true); setR(await post("/api/loadtest", { concurrent: n })); setBusy(false); }}>Run</button>
      </div>
      {r && <p className="out">{r.requests} requests in {r.wallMs} ms · {r.qps}/s · p50 {r.p50} ms · p95 {r.p95} ms · p99 {r.p99} ms</p>}
    </section>
  );
}

createRoot(document.getElementById("root")!).render(
  <main>
    <h1>Prospect search desk</h1>
    <p className="muted">A buyer data search service over 150,000 synthetic contacts: React interface, Express API, a JSON-schema filter that a model or a rule parser fills in, and a browser extension panel. All data is invented.</p>
    <Search />
    <Extension />
    <Load />
  </main>,
);
