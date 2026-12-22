import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

type Scenario = { id: string; title: string; shows: string; patient: { pmsId: string; firstName: string; lastName: string }; payer: { name: string }; procedure: { cdt: string; label: string } };
type Event = { id: number; kind: string; tool: string | null; detail: string; chosen_by: string | null };
type Problem = { rule: string; detail: string; source: string };
type Values = Record<string, number | boolean | null>;
type Verification = { id: number; scenario: string; status: string; breakdown: Values | null; problems: Problem[]; request270: string | null; response271: string | null; events: Event[] };
type State = { verifications: Verification[]; pms: { pms_id: string; version: number; breakdown: Values; written_by: string; note: string | null }[]; database: string; queue: string };

const LABELS: Record<string, string> = { active: "Active", annualMax: "Annual max", annualRemaining: "Remaining", deductible: "Deductible", deductibleRemaining: "Deductible left", preventivePct: "Preventive, plan pays", basicPct: "Basic, plan pays", majorPct: "Major, plan pays", preventivePerYear: "Cleanings a year" };
const show = (k: string, v: number | boolean | null) => (v === null ? "not returned" : typeof v === "boolean" ? (v ? "yes" : "no") : k.endsWith("Pct") ? `${v}%` : k.endsWith("PerYear") ? `${v}` : `$${v}`);
const STATUS: Record<string, string> = { queued: "Queued", running: "Running", verified: "Verified", review: "Needs a person", resolved: "Resolved by a person" };

async function call(path: string, body?: object) {
  const res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  const json = await res.json().catch(() => ({ error: `HTTP ${res.status}` }));
  if (!res.ok) throw new Error(json.error);
  return json;
}

function Breakdown({ values }: { values: Values }) {
  return <dl className="values">{Object.entries(LABELS).map(([k, label]) => <div key={k}><dt>{label}</dt><dd>{show(k, values[k] ?? null)}</dd></div>)}</dl>;
}

function Card({ v, s, act }: { v: Verification; s?: Scenario; act: (f: () => Promise<unknown>) => void }) {
  const [note, setNote] = useState("");
  const [remaining, setRemaining] = useState("");
  const [verdict, setVerdict] = useState("");
  return (
    <article className={`card ${v.status}`} data-testid={`run-${v.scenario}`}>
      <header>
        <b>#{v.id} {s?.patient.firstName} {s?.patient.lastName}</b> <span>{s?.procedure.cdt} {s?.procedure.label} · {s?.payer.name}</span>
        <em>{STATUS[v.status] ?? v.status}</em>
      </header>
      <ol className="trace">
        {v.events.map((e) => <li key={e.id} className={e.kind}>{e.tool && <code>{e.tool}</code>} {e.detail} {e.chosen_by && <small>{e.chosen_by}</small>}</li>)}
      </ol>
      {v.status === "review" && (
        <div className="review">
          <h3>Why this needs you</h3>
          <ul>{v.problems.map((p, i) => <li key={i}><span className="tag">{p.source}</span> {p.detail}</li>)}</ul>
          {v.breakdown && !v.problems.some((p) => p.rule === "grounded-in-271") && (
            <form onSubmit={(e) => { e.preventDefault(); act(() => call(`/api/verifications/${v.id}/resolve`, { note, values: remaining ? { annualRemaining: Number(remaining) } : undefined })); }}>
              <input aria-label="Corrected remaining benefit" placeholder="Remaining $ (only if corrected)" inputMode="numeric" value={remaining} onChange={(e) => setRemaining(e.target.value)} />
              <input aria-label="How was this confirmed" placeholder="How was this confirmed?" value={note} onChange={(e) => setNote(e.target.value)} />
              <button>Confirm and write to practice system</button>
            </form>
          )}
          <button className="quiet" onClick={() => act(() => call(`/api/verifications/${v.id}/resend`, {}))}>Send the 270 again</button>
        </div>
      )}
      {v.breakdown && <Breakdown values={v.breakdown} />}
      {v.response271 && <button className="quiet" onClick={() => act(async () => setVerdict((await call(`/api/verifications/${v.id}/replay`)).verdict))}>Replay the 271: our bug or theirs?</button>}
      {verdict && <p className="verdict">{verdict}</p>}
      {v.request270 && <details><summary>Raw 270 and 271</summary><pre>{v.request270}</pre><pre>{v.response271 ?? "No response received."}</pre></details>}
    </article>
  );
}

function App() {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [state, setState] = useState<State | null>(null);
  const [error, setError] = useState("");
  const [inject, setInject] = useState(false);
  const load = useCallback(() => call("/api/state").then(setState).catch((e) => setError(e.message)), []);
  useEffect(() => {
    call("/api/scenarios").then(setScenarios).catch((e) => setError(e.message));
    load();
    const t = setInterval(load, 1500);
    return () => clearInterval(t);
  }, [load]);
  const act = (f: () => Promise<unknown>) => { setError(""); f().then(load).catch((e) => setError(e.message)); };
  const waiting = state?.verifications.filter((v) => v.status === "review").length ?? 0;
  return (
    <main>
      <h1>Dental insurance verification desk</h1>
      <p className="lead">A wrong benefit breakdown becomes a denied claim weeks later. Here an agent checks eligibility with the payer (X12 270/271), writes the breakdown into the practice management system only when every number traces to the payer's response, and hands the rest to a person with the context to finish it.</p>
      <p className="note">All patients, payers and responses are invented. The clearinghouse and practice system are simulated.</p>
      {error && <p className="error" role="alert">{error}</p>}
      <section>
        <h2>1. Verify an appointment</h2>
        <label className="inject"><input type="checkbox" checked={inject} onChange={(e) => setInject(e.target.checked)} /> Make the next draft wrong (read coinsurance backwards) and see it caught</label>
        <div className="grid">
          {scenarios.map((s) => (
            <button key={s.id} data-testid={s.id} className="pick" onClick={() => { act(() => call("/api/verifications", { scenario: s.id, faultInjection: inject })); setInject(false); }}>
              <b>{s.title}</b><span>{s.shows}</span>
            </button>
          ))}
        </div>
      </section>
      <section>
        <h2>2. Agent runs and exception queue <span className="count">{waiting} waiting</span></h2>
        {!state?.verifications.length && <p className="note">Nothing yet. Pick an appointment above.</p>}
        {state?.verifications.map((v) => <Card key={v.id} v={v} s={scenarios.find((s) => s.id === v.scenario)} act={act} />)}
      </section>
      <section>
        <h2>3. Practice management system</h2>
        {!state?.pms.length && <p className="note">No benefits written yet.</p>}
        {state?.pms.map((p) => <article className="card" key={p.pms_id}><header><b>{p.pms_id}</b> <span>version {p.version}, written by {p.written_by}{p.note ? `: ${p.note}` : ""}</span></header><Breakdown values={p.breakdown} /></article>)}
      </section>
      <footer>
        <button className="quiet" onClick={() => act(() => call("/api/reset", {}))}>Reset demo data</button>
        {state && <span>{state.database} · {state.queue}</span>}
      </footer>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
