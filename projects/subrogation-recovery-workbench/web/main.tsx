import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Screen = { recoverable: boolean; reasons: string[]; gross: number; expected: number; solDate: string; daysToSol: number; forum: string; evidenceScore: number; priority: number };
type Row = { id: string; lossDate: string; state: string; description: string; paid: number; deductible: number; tortCarrier: string; insuredFaultPct: number; evidence: string[]; status: string; screen: Screen };
type Draft = { text: string; tier: string; label: string; problems: string[]; rejected?: string[] };
type Snap = { depth: { screen: number; letter: number; dlq: number }; dlq: { id: string; error: string; receives: number }[]; objects: string[]; trace: { at: number; text: string }[] };

const call = (u: string, body?: unknown) =>
  fetch(u, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body ?? {}) }).then(async (r) => ({ ok: r.ok, body: await r.json() }));
const usd = (n: number) => `$${n.toLocaleString("en-US")}`;

const FILTERS: { name: string; q: string }[] = [
  { name: "All open cases", q: '{ "status": "open" }' },
  { name: "Has a responsible third party", q: '{ "status": "open", "tortCarrier": { "$ne": "none" } }' },
  { name: "Insured less than 51% at fault, paid over $10k", q: '{ "insuredFaultPct": { "$lt": 51 }, "paid": { "$gte": 10000 } }' },
  { name: "Texas or California", q: '{ "$or": [ { "state": "TX" }, { "state": "CA" } ] }' },
];

const GOOD = { id: "C-2001", lossDate: "2026-02-10", state: "CA", paid: 8800, deductible: 500, tortCarrier: "Redwood Mutual", tortCarrierSignatory: true, tortPolicyLimit: 50000, insuredFaultPct: 0, evidence: ["photos", "police-report"], description: "Parked car hit in a lot." };
const POISON = { id: "C-2002", lossDate: "2026-02-11", state: "TX", deductible: 500 };

function Cases() {
  const [q, setQ] = useState(FILTERS[0]!.q);
  const [rows, setRows] = useState<Row[]>([]);
  const [err, setErr] = useState("");
  const [sel, setSel] = useState<Row | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  const run = async (text = q) => {
    let filter: unknown;
    try { filter = JSON.parse(text); } catch { return setErr("That is not valid JSON."); }
    const r = await call("/api/cases/query", { filter });
    if (!r.ok) return setErr(r.body.error);
    setErr(""); setRows(r.body);
  };
  useEffect(() => { run(); }, []);

  const pick = (r: Row) => { setSel(r); setDraft(null); setMsg(""); };
  const write = async () => {
    if (!sel) return;
    setBusy(true); setDraft(null);
    const r = await call(`/api/cases/${sel.id}/letter`);
    setBusy(false);
    r.ok ? setDraft(r.body) : setMsg(r.body.error);
  };
  const send = async () => {
    if (!sel) return;
    const r = await call(`/api/cases/${sel.id}/send`);
    setMsg(r.ok ? `Demand recorded for ${sel.id} via ${r.body.forum}.` : r.body.error);
    run();
  };

  return (
    <div>
      <div className="card">
        <b>Find cases with a MongoDB-style filter</b>
        <p className="muted">Pick a preset or edit the filter document. Operators supported: $eq $ne $gt $gte $lt $lte $in $nin $exists $and $or, dotted paths.</p>
        {FILTERS.map((f) => <button key={f.name} className="alt" onClick={() => { setQ(f.q); run(f.q); }}>{f.name}</button>)}
        <textarea rows={3} value={q} onChange={(e) => setQ(e.target.value)} aria-label="filter" />
        <button onClick={() => run()}>Run query</button>
        {err && <span className="err">{err}</span>}
      </div>
      <div className="card">
        <table>
          <thead><tr><th>Case</th><th>State</th><th>Paid</th><th>Expected recovery</th><th>Days to limitation</th><th>Route</th><th>Priority</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className={`row ${sel?.id === r.id ? "sel" : ""}`} onClick={() => pick(r)} data-case={r.id}>
                <td>{r.id}{r.status === "demand-sent" && <> <span className="tag ok">sent</span></>}</td><td>{r.state}</td><td>{usd(r.paid)}</td>
                <td>{r.screen.recoverable ? usd(r.screen.expected) : <span className="tag no">not recoverable</span>}</td>
                <td>{r.screen.daysToSol}</td><td>{r.screen.forum}</td><td>{r.screen.priority}</td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={7}>No cases match.</td></tr>}
          </tbody>
        </table>
      </div>
      {sel && (
        <div className="card" data-testid="detail">
          <h3 style={{ margin: 0 }}>{sel.id} · {sel.tortCarrier}</h3>
          <p>{sel.description}</p>
          <p className="muted">Evidence: {sel.evidence.join(", ") || "none"} (score {sel.screen.evidenceScore}/100) · limitation date {sel.screen.solDate}</p>
          {sel.screen.reasons.map((x) => <div key={x} className={`tag ${sel.screen.recoverable ? "warn" : "no"}`} style={{ marginRight: 6 }}>{x}</div>)}
          <div style={{ marginTop: 8 }}>
            <button disabled={!sel.screen.recoverable || busy} onClick={write}>{busy ? "Drafting…" : "Draft demand letter with AI"}</button>
            <button className="alt" disabled={!sel.screen.recoverable || sel.status === "demand-sent"} onClick={send}>Record demand as sent</button>
          </div>
          {draft && (
            <div data-testid="draft">
              <div className="letter">{draft.text}</div>
              <p className="muted">Answered by: <b>{draft.tier}</b>{draft.label && ` · ${draft.label}`}</p>
              {draft.rejected && <p className="muted" data-testid="rejected">Rejected model draft: {draft.rejected.join(" ")}</p>}
              <p className={draft.problems.length ? "err" : "muted"}>Figure check: {draft.problems.length ? draft.problems.join(" ") : "every dollar amount matches the case file, demanded amount and 30-day deadline present."}</p>
            </div>
          )}
          {msg && <p data-testid="msg">{msg}</p>}
        </div>
      )}
    </div>
  );
}

function Pipeline() {
  const [snap, setSnap] = useState<Snap | null>(null);
  const [obj, setObj] = useState("");
  const load = () => fetch("/api/pipeline").then((r) => r.json()).then(setSnap);
  useEffect(() => { load(); }, []);
  const fire = async (e: unknown) => { const r = await call("/api/events/claim-paid", e); setSnap(r.body); };
  const open = (k: string) => fetch(`/api/pipeline/object?key=${encodeURIComponent(k)}`).then((r) => r.json()).then((d) => setObj(d.body));
  return (
    <div>
      <div className="card">
        <b>claim.paid event flow</b>
        <p className="muted">The same handler functions run here against an in-memory queue and object store, and as AWS Lambda handlers in <code>serverless/template.yaml</code> (SQS, S3, API Gateway, least-privilege IAM). A message that fails 3 receives goes to the dead-letter queue.</p>
        <button onClick={() => fire(GOOD)}>Send a valid claim.paid event</button>
        <button className="alt" onClick={() => fire(POISON)}>Send a malformed event</button>
        <button className="alt" onClick={() => fire(JSON.stringify({ ...GOOD, id: "C-2003", paid: 120000 }))}>Send a large claim</button>
      </div>
      {snap && (
        <>
          <div>
            <span className="depth">screen queue<b>{snap.depth.screen}</b></span>
            <span className="depth">letter queue<b>{snap.depth.letter}</b></span>
            <span className="depth">dead-letter<b data-testid="dlq">{snap.depth.dlq}</b></span>
            <span className="depth">S3 objects<b>{snap.objects.length}</b></span>
          </div>
          <div className="card">
            <b>Trace</b>
            <pre data-testid="trace">{snap.trace.map((t) => t.text).join("\n") || "No events yet."}</pre>
            {snap.dlq.map((m) => <div key={m.id} className="tag no">{m.id}: {m.error}</div>)}
            {snap.objects.map((k) => <button key={k} className="alt" onClick={() => open(k)}>{k}</button>)}
            {obj && <pre data-testid="object">{obj}</pre>}
          </div>
        </>
      )}
    </div>
  );
}

function App() {
  const [tab, setTab] = useState<"cases" | "pipeline">("cases");
  return (
    <>
      <header>
        <h1>Subrogation recovery workbench</h1>
        <p>Find the paid claims worth chasing, see why, draft the demand with AI that is checked against the case file, and watch the event pipeline behind it.</p>
      </header>
      <main>
        <nav>
          <button className={tab === "cases" ? "on" : "alt"} onClick={() => setTab("cases")}>1. Cases</button>
          <button className={tab === "pipeline" ? "on" : "alt"} onClick={() => setTab("pipeline")}>2. Event pipeline</button>
        </nav>
        {tab === "cases" ? <Cases /> : <Pipeline />}
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
