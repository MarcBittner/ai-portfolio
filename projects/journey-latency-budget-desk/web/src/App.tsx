import { useCallback, useEffect, useRef, useState } from "react";
import { analyse, decide, search, type Inputs } from "./api";
import { Data } from "./Data";
import { Plan } from "./Plan";
import { Timeline } from "./Timeline";
import type { Analysis, Change, Decision, Journey, Search } from "./types";
import { bare, headline, seconds, toggle } from "./view";

const KEY = "journey-latency-budget-desk";
const EMPTY: Inputs = { traces: null, standards: null, changes: [] };

function remembered(): Inputs {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "");
    if (Array.isArray(s.changes) && (s.standards === null || typeof s.standards === "string")) return { ...EMPTY, standards: s.standards, changes: s.changes };
  } catch { /* nothing saved, or storage is off */ }
  return EMPTY;
}

const STATE = { holds: "✓ holds", misses: "✕ broken", unproven: "? not proven" };

function Journeys({ a }: { a: Analysis }) {
  const planned = a.changes.length > 0;
  const pair = (j: Journey, i: number, f: (x: Journey) => string) => {
    const before = f(j), after = f(a.journeys[i]);
    return !planned || before === after ? before : <>{before} <span className="arrow">→</span> <strong>{after}</strong></>;
  };
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Customer journey</th><th>Promise</th><th>Late requests</th><th>95 in 100 done by</th><th>End with a person</th><th>Model cost</th><th>Promise {planned ? "with the plan" : "today"}</th></tr></thead>
        <tbody>
          {a.today.map((j, i) => {
            const now = a.journeys[i];
            return (
              <tr key={j.name}>
                <th scope="row">{j.name}</th>
                <td>{j.on_time_pct}% in {seconds(j.promise_ms)}</td>
                <td>{pair(j, i, (x) => `${x.late} of ${x.n}`)}<small>{j.allowed >= 0 ? `at most ${j.allowed} to prove it` : "too few requests to prove it"}</small></td>
                <td>{pair(j, i, (x) => seconds(x.p95))}<small>{now.provable_ms !== null && `could prove ${seconds(Math.ceil(now.provable_ms / 10) * 10)}`}</small></td>
                <td>{pair(j, i, (x) => `${x.handover_pct.toFixed(1)}%`)}<small>limit {j.max_handover_pct}%</small></td>
                <td>{pair(j, i, (x) => `$${x.cost.toFixed(4)}`)}<small>{j.max_cost_usd !== null && `limit $${j.max_cost_usd}`}</small></td>
                <td><span className={now.ok ? "good" : "bad"}>{now.ok ? "✓ holds" : now.time === "holds" ? "✕ fails another limit" : STATE[now.time]}</span></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Teams({ a }: { a: Analysis }) {
  const totals = Object.entries(a.budget_totals);
  return (
    <section>
      <h2>What each team sees, and what the customer waits for</h2>
      <p>Each team measures its own time, one call at a time. The customer waits for all calls, failed ones too.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Step</th><th>Team dashboard: 95% of calls</th><th>Team budget per call</th><th>Average wait in a late request</th><th>Of that, failed calls</th>{totals.length > 0 && <th>New budget per request, retries included</th>}</tr></thead>
          <tbody>
            {a.steps.map((s) => (
              <tr key={s.step}>
                <th scope="row">{s.step}<small>{s.team}</small></th>
                <td>{seconds(s.own_p95)} {s.budget_ms !== null && <span className={s.inside_budget ? "good" : "bad"}>{s.inside_budget ? "✓ inside" : "✕ over"}</span>}</td>
                <td>{s.budget_ms === null ? "not set" : seconds(s.budget_ms)}</td>
                <td className={s.late_failed > 0 && s === a.steps[0] ? "hot" : ""}>{s.late_wait ? seconds(s.late_wait) : "none"}</td>
                <td>{s.late_failed ? seconds(s.late_failed) : "none"}</td>
                {totals.length > 0 && <td>{s.new_budgets.map((b) => <div key={b.journey}>{seconds(b.ms)}<small>{b.journey}{b.beside && ", runs beside another step, not in the sum"}</small></div>)}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {totals.map(([name, t]) => (
        <p key={name}>{name}: the new budgets add up to {seconds(t.total)}. {t.inside_pct.toFixed(0)}% of requests kept every one of them, and {t.late_inside === 0 ? "none of those was late" : `${t.late_inside} of those were still late`}.</p>
      ))}
      {a.layers.map((l) => (
        <p key={l.outer + l.inner}>Two layers retry the same work: <b>{l.outer}</b> and, below it, <b>{l.inner}</b>. One request made up to {l.most_calls} model or service calls there.</p>
      ))}
    </section>
  );
}

function Record({ inputs, a }: { inputs: Inputs; a: Analysis }) {
  const [d, setD] = useState<Decision | null>(null);
  const [state, setState] = useState("");
  const current = useRef(a);
  current.current = a;
  useEffect(() => { setD(null); setState(""); }, [a]);
  async function write() {
    setState("Writing...");
    try {
      const out = await decide(inputs);
      if (current.current === a) { setD(out); setState(""); }
    } catch (e) { if (current.current === a) setState((e as Error).message); }
  }
  return (
    <section>
      <h2>Decision record</h2>
      <p>For the teams that have to move: the decision, the owner of each change, the new budgets and when to go back.</p>
      <div className="controls">
        <button className="primary" onClick={write} disabled={state === "Writing..."}>Write decision record</button>
        {d && <a download="decision-record.md" href={`data:text/markdown;charset=utf-8,${encodeURIComponent(d.markdown)}`}>Download as Markdown</a>}
      </div>
      {state && <p role="status">{state}</p>}
      {d && <>
        <p className="source"><b>Covering note: {d.note.written_by === "model" ? `written by a model (${d.note.source})` : "written by rules, no model"}.</b> {d.note.check}. Everything below the note is always written by rules.</p>
        <pre>{d.markdown}</pre>
      </>}
    </section>
  );
}

export function App() {
  const [inputs, setInputs] = useState<Inputs>(remembered);
  const [a, setA] = useState<Analysis | null>(null);
  const [found, setFound] = useState<Search | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [tries, setTries] = useState(0);
  const latest = useRef(inputs);
  latest.current = inputs;

  useEffect(() => {
    const stop = new AbortController();
    setBusy(true);
    try { localStorage.setItem(KEY, JSON.stringify(inputs.traces === null ? { standards: inputs.standards, changes: inputs.changes } : { standards: null, changes: [] })); } catch { /* storage is off or full */ }
    analyse(inputs, stop.signal)
      .then((r) => { setA(r); setError(""); })
      .catch((e) => { if (!stop.signal.aborted) setError(e.message); })
      .finally(() => { if (!stop.signal.aborted) setBusy(false); });
    return () => stop.abort();
  }, [inputs, tries]);

  const setPlan = useCallback((changes: Change[]) => setInputs((i) => ({ ...i, changes: changes.map(bare) })), []);

  async function find() {
    const asked = inputs;
    setBusy(true);
    try {
      const r = await search(asked);
      if (latest.current !== asked) return;
      setFound(r);
      setError("");
      if (r.already) setPlan([]);
      else if (r.best.length) setPlan(r.best[0].changes);
      else setBusy(false);
    } catch (e) { if (latest.current === asked) { setError((e as Error).message); setBusy(false); } }
  }

  const reset = () => { setFound(null); setInputs({ ...EMPTY }); };
  const top = a?.steps[0];
  const lateCount = a?.today.reduce((n, j) => n + j.late, 0) ?? 0;

  return (
    <main>
      <header>
        <p className="brand">Journey latency budget desk</p>
        <nav>
          <a href="#data">Use your own traces</a>
          <button onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      {error && <div className="error" role="alert"><p>{error}</p><button onClick={() => setTries((t) => t + 1)}>Try again</button>{a && <p>What you see below is the last result that worked.</p>}</div>}
      {!a && !error && <p role="status">Replaying the recorded requests...</p>}
      {a && (
        <div className={busy ? "busy" : ""} aria-busy={busy}>
          <h1>{headline(a)}</h1>
          <p className="lead">
            {a.requests} recorded requests{inputs.traces === null ? " of an invented title company" : ""}.{" "}
            {lateCount > 0 && top && top.late_wait > 0 && <>In a late one, <b>{seconds(top.late_wait)}</b> of the wait is at <b>{top.step}</b> ({top.team}){top.late_failed > 0 && <>, and <b>{seconds(top.late_failed)}</b> of that is calls that failed</>}.</>}
          </p>
          {(Object.keys(a.skipped).length > 0 || a.unmatched > 0) && (
            <p className="note">Left out: {[...Object.entries(a.skipped).map(([w, n]) => `${n} because ${w}`), ...(a.unmatched ? [`${a.unmatched} because no journey in the standards starts there`] : [])].join("; ")}.</p>
          )}
          <Journeys a={a} />
          <Timeline a={a} />
          <Plan a={a} plan={inputs.changes} found={found} busy={busy} onToggle={(c) => setPlan(toggle(inputs.changes, c))}
            onSearch={find} onUse={setPlan} onClear={() => setPlan([])} />
          <Teams a={a} />
          <Record inputs={inputs} a={a} />
        </div>
      )}
      <Data traces={inputs.traces} standards={inputs.standards} onUse={(traces, standards) => {
        setFound(null);
        setInputs((i) => ({ traces, standards, changes: traces === i.traces ? i.changes : [] }));
        window.scrollTo({ top: 0 });
      }} />
    </main>
  );
}
