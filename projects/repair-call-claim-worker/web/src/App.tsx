import { useEffect, useRef, useState } from "react";
import type { Call, Decision, Fault, Replay, State } from "./types";
import { day, heardFields, marked, money, nextStep, RESULT } from "./view";

async function send<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body ?? {}),
  });
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `Request failed (${r.status})`);
  return r.json() as Promise<T>;
}

const getState = async (): Promise<State> => {
  const r = await fetch("/api/state");
  if (!r.ok) throw new Error(`The app did not answer (${r.status})`);
  return r.json();
};

const STATUS: Record<Call["status"], string> = {
  open: "Shop waiting", unknown: "Write not confirmed", authorized: "Authorized", denied: "Denied",
  referred: "With an adjudicator", duplicate: "Existing number given",
};

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [selected, setSelected] = useState("call-1");
  const [fault, setFault] = useState<Fault>("lost_reply");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [replay, setReplay] = useState<Replay | null>(null);

  useEffect(() => { getState().then(setState, (e: Error) => setError(e.message)); }, []);

  async function run(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
      await getState().then(setState, () => undefined);
    } finally {
      setBusy(false);
    }
  }

  if (!state) return <main><h1>Repair call claim worker</h1><p role={error ? "alert" : undefined}>{error || "Loading"}</p></main>;
  const call = state.calls.find((c) => c.id === selected)!;
  const step = nextStep(call);
  const writes = step?.path === "finish" && call.decision?.outcome === "authorize";

  return (
    <main>
      <header>
        <div>
          <h1>Shop on the line: is this repair covered, and for how much?</h1>
          <p>Extended service contract claims. The worker takes the call, checks the contract, prices each line and writes the authorization. All data is invented.</p>
        </div>
        <button className="quiet" disabled={busy} onClick={() => run(async () => {
          setState(await send<State>("/api/reset"));
          setSelected("call-1");
          setReplay(null);
          setFault("lost_reply");
        })}>Reset sample data</button>
      </header>

      <nav aria-label="Calls">
        {state.calls.map((c) => (
          <button key={c.id} className="tab" aria-pressed={c.id === selected} onClick={() => { setSelected(c.id); setError(""); }}>
            {c.title}<small className={c.status}>{STATUS[c.status]}</small>
          </button>
        ))}
      </nav>

      <section className={`bar ${call.status}`} aria-label="Next step">
        <Headline call={call} />
        {writes && (
          <label>Administrator's system
            <select value={fault} onChange={(e) => setFault(e.target.value as Fault)}>
              <option value="lost_reply">Saves it, but the reply is lost</option>
              <option value="not_saved">Times out before saving</option>
              <option value="none">Answers normally</option>
            </select>
          </label>
        )}
        {step && (
          <button disabled={busy} onClick={() => run(async () =>
            setState(await send<State>(`/api/calls/${call.id}/${step.path}`, step.path === "finish" ? { fault: writes ? fault : "none" } : {})))}>
            {busy ? "Working" : step.label}
          </button>
        )}
        {error && <p role="alert">{error}</p>}
      </section>

      <div className="two">
        <Conversation call={call} />
        <section className="panel">
          <h2>Contract {call.contract.number}</h2>
          <p>{call.contract.vehicle}. {call.contract.plan_text}.</p>
          <dl>
            <div><dt>Runs</dt><dd>{day(call.contract.start)} to {day(call.contract.end)}</dd></div>
            <div><dt>Mileage limit</dt><dd>{call.contract.max_odometer.toLocaleString("en-US")}</dd></div>
            <div><dt>Last reading on file</dt><dd>{call.contract.last_odometer.toLocaleString("en-US")}</dd></div>
            <div><dt>Deductible</dt><dd>{money(call.contract.deductible)}</dd></div>
            <div><dt>Labor rate paid up to</dt><dd>{money(call.contract.rate_cap)}</dd></div>
          </dl>
          {call.decision && call.decision.checks.length > 0 && (
            <ul className="checks">
              {call.decision.checks.map((k) => (
                <li key={k.key} className={k.ok ? "ok" : "bad"}>
                  <b>{k.ok ? "Yes" : "No"}</b><span>{k.label}<small>{k.detail}. Clause {k.clause}</small></span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {call.decision && call.decision.lines.length > 0 && <Lines d={call.decision} />}

      <div className="two">
        <section className="panel">
          <h2>What the worker did</h2>
          {call.steps.length ? <ol>{call.steps.map((s, i) => <li key={i}>{s}</li>)}</ol> : <p>Nothing yet.</p>}
        </section>
        <section className="panel">
          <h2>Saved in the administrator's system</h2>
          <p>A separate database. The worker sees it only when it looks something up.</p>
          <div className="scroll"><table>
            <thead><tr><th>Number</th><th>Contract</th><th>Repair order</th><th className="n">Amount</th></tr></thead>
            <tbody>
              {state.administrator.map((a) => (
                <tr key={a.number}><td>{a.number}</td><td>{a.contract}</td><td>{a.repair_order}</td><td className="n">{money(a.total)}</td></tr>
              ))}
              {!state.administrator.length && <tr><td colSpan={4}>No authorizations</td></tr>}
            </tbody>
          </table></div>
        </section>
      </div>

      <Past replay={replay} busy={busy} onRun={() => run(async () => setReplay(await send<Replay>("/api/replay")))} />
    </main>
  );
}

function Headline({ call }: { call: Call }) {
  const d = call.decision;
  const missing = d?.missing.map((m) => m.replace("_", " ")).join(", ");
  let title = "Shop is waiting for an answer";
  let text = "Nothing has been read from this call yet.";
  if (call.status !== "open") {
    title = call.number ? `${STATUS[call.status]}: ${call.number}` : STATUS[call.status];
    text = call.status === "authorized" && d ? `${money(d.total)}. The shop has the number and can start.` : "";
  } else if (d) {
    title = RESULT[d.outcome];
    if (d.outcome === "ask") title += missing ? `: exact ${missing} missing` : "";
    if (d.outcome === "authorize") title += ` ${money(d.total)} of ${money(d.asked)} asked`;
    text = d.reason;
  }
  return <div className="headline" aria-live="polite"><strong>{title}</strong>{text && <span>{text}</span>}</div>;
}

function Conversation({ call }: { call: Call }) {
  const talk = useRef<HTMLDivElement>(null);
  const r = call.reading;
  const quotes = r ? [...Object.values(r.quotes), ...r.lines.map((l) => l.quote)] : [];
  const moved = call.say !== "" || call.steps.length > 1;
  useEffect(() => { talk.current?.scrollTo({ top: moved ? talk.current.scrollHeight : 0 }); }, [call.id, call.transcript.length, call.say, moved]);
  return (
    <section className="panel">
      <h2>The call</h2>
      <div className="talk" ref={talk} tabIndex={0} aria-label="Transcript">
        {call.transcript.map((t, i) => (
          <p key={i} className={t.who}><b>{t.who}</b> {t.who === "Worker" ? t.text : marked(t.text, quotes).map((s, j) =>
            s.used ? <mark key={j}>{s.text} </mark> : <span key={j}>{s.text} </span>)}</p>
        ))}
        {call.say && <p className="Worker now"><b>Worker</b> {call.say}</p>}
      </div>
      {r && call.heard_by && <>
        <h3>Heard</h3>
        <p className="source">Read by: <b>{call.heard_by.source === "model" ? `language model (${call.heard_by.label})` : "written rules, no model"}</b>. {call.heard_by.note}.</p>
        <dl>{heardFields(r).map((f) => (
          <div key={f.label}><dt>{f.label}</dt><dd title={f.quote}>{f.value ?? <em>{f.quote ? "Not exact" : "Not said"}</em>}</dd></div>
        ))}</dl>
      </>}
    </section>
  );
}

function Lines({ d }: { d: Decision }) {
  const priced = d.outcome === "authorize";
  return (
    <section className="panel">
      <h2>Repair lines{!priced && " (the lines alone; the result is above)"}</h2>
      <div className="scroll"><table className="lines">
        <thead><tr><th>Part</th><th className="n">Shop asks</th><th className="n">Contract pays</th><th className="n">Hours</th><th>Why</th></tr></thead>
        <tbody>
          {d.lines.map((l, i) => (
            <tr key={i} className={l.status}>
              <td><b>{l.name}</b><small>{l.status === "approved" ? "Covered" : "Not covered"}</small></td>
              <td className="n">{money(l.asked)}</td><td className="n">{money(l.paid)}</td>
              <td className="n">{l.hours_paid} of {l.hours}</td>
              <td>{l.why}. Clause {l.clause}.{l.notes.map((n) => <small key={n}>{n}</small>)}</td>
            </tr>
          ))}
        </tbody>
        {priced && <tfoot>
          <tr><td>Deductible</td><td /><td className="n">-{money(d.deductible)}</td><td /><td>Once per visit</td></tr>
          <tr><td><b>Total</b></td><td className="n">{money(d.asked)}</td><td className="n"><b>{money(d.total)}</b></td><td /><td /></tr>
        </tfoot>}
      </table></div>
    </section>
  );
}

function Past({ replay, busy, onRun }: { replay: Replay | null; busy: boolean; onRun: () => void }) {
  const verdict = { same: "Same answer", amount: "Different amount", handed: "Left to a person", wrong: "Opposite answer" };
  return (
    <section className="panel">
      <div className="row">
        <h2>Before it goes live: six calls that adjudicators already decided</h2>
        <button className="quiet" disabled={busy} onClick={onRun}>Replay past calls</button>
      </div>
      {!replay ? <p>The same worker runs over them, and its answers are set beside what people did.</p> : <>
        <p><b>{replay.summary.same} same, {replay.summary.amount} different amount, {replay.summary.handed} left to a person, {replay.summary.wrong} opposite.</b> Calls read by a model: {replay.rows.filter((r) => r.source === "model").length} of {replay.rows.length}.</p>
        <div className="scroll"><table className="lines">
          <thead><tr><th>Call</th><th>Adjudicator</th><th>Worker</th><th>Result</th><th>Why</th></tr></thead>
          <tbody>{replay.rows.map((r) => (
            <tr key={r.id} className={r.verdict}>
              <td>{r.title}</td>
              <td>{RESULT[r.human]}{r.human === "authorize" && ` ${money(r.human_total)}`}</td>
              <td>{r.worker === "ask" ? "Asks the shop" : RESULT[r.worker]}{r.worker === "authorize" && ` ${money(r.worker_total)}`}</td>
              <td><b>{verdict[r.verdict]}</b>{r.difference ? <small>{r.difference < 0 ? "Worker pays less by " : "Worker pays more by "}{money(Math.abs(r.difference))}</small> : null}</td>
              <td>{r.why}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </>}
    </section>
  );
}
