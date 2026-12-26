import { useEffect, useRef, useState } from "react";
import type { Call, Decision, Fault, Replay, State } from "./types";
import { day, heardFields, marked, money, nextCall, nextStep, RESULT } from "./view";

const request = (path: string, init?: RequestInit) =>
  fetch(path, init).catch(() => { throw new Error("The app did not answer. Check the connection and press the button again."); });

async function send<T>(path: string, body?: unknown): Promise<T> {
  const r = await request(path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body ?? {}),
  });
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `Request failed (${r.status})`);
  return r.json() as Promise<T>;
}

const getState = async (): Promise<State> => {
  const r = await request("/api/state");
  if (!r.ok) throw new Error(`The app did not answer (${r.status})`);
  return r.json();
};

const STATUS: Record<Call["status"], string> = {
  open: "Shop waiting", unknown: "Write not confirmed", authorized: "Authorized", denied: "Denied",
  referred: "With an adjudicator", duplicate: "Existing number given",
};

const inAddress = () => location.hash.slice(1) || "call-1";

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [selected, setSelected] = useState(inAddress);
  const [fault, setFault] = useState<Fault>("lost_reply");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<"" | "reset" | "step" | "replay" | "load">("");
  const [replay, setReplay] = useState<Replay | null>(null);

  const load = () => run("load", async () => setState(await getState()));
  useEffect(() => {
    void load();
    const moved = () => { setSelected(inAddress()); setError(""); };
    addEventListener("hashchange", moved);
    return () => removeEventListener("hashchange", moved);
  }, []);

  async function run(what: typeof busy, work: () => Promise<void>) {
    setBusy(what);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
      await getState().then(setState, () => undefined);
    } finally {
      setBusy("");
    }
  }

  if (!state) return <main><h1>Repair call claim worker</h1>{error
    ? <><p role="alert">{error}</p><div><button disabled={!!busy} onClick={load}>Try again</button></div></> : <p>Loading</p>}</main>;
  const call = state.calls.find((c) => c.id === selected) ?? state.calls[0];
  const step = nextStep(call);
  const writes = step?.path === "finish" && call.decision?.outcome === "authorize";
  const next = step ? undefined : nextCall(state.calls, call.id);
  const lines = call.decision && call.decision.lines.length > 0 && <Lines d={call.decision} />;
  // What matters now comes first: the price while it is being decided, the two systems once something was sent.
  const priced = call.decision?.outcome === "authorize";
  const systems = <Systems call={call} state={state} />;

  return (
    <main>
      <header>
        <div>
          <h1>Repair shop on the line: is this repair covered, and for how much?</h1>
          <p>For the claims desk behind a vehicle service contract. An AI worker reads the shop's call, checks the contract, prices each repair line and saves the authorization once, even when the claim system does not answer. Five sample calls, all invented.</p>
        </div>
        <button className="quiet" disabled={!!busy} onClick={() => run("reset", async () => {
          setState(await send<State>("/api/reset"));
          if (location.hash) location.hash = "call-1";
          setReplay(null);
          setFault("lost_reply");
        })}>Reset sample data</button>
      </header>

      <nav aria-label="Calls">
        {state.calls.map((c) => (
          <button key={c.id} className="tab" aria-pressed={c.id === call.id} onClick={() => { location.hash = c.id; }}>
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
          <button disabled={!!busy} onClick={() => run("step", async () =>
            setState(await send<State>(`/api/calls/${call.id}/${step.path}`, step.path === "finish" ? { fault: writes ? fault : "none" } : {})))}>
            {busy === "step" ? "Working" : step.label}
          </button>
        )}
        {next && <button className="quiet" onClick={() => { location.hash = next.id; }}>Next call: {next.title}</button>}
        {error && <p role="alert">{error}</p>}
      </section>

      {call.status !== "open" && systems}
      {priced && lines}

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
            <div><dt>Pays at most, all claims</dt><dd>{money(call.contract.vehicle_value)}</dd></div>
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
          <details><summary>Read the contract clauses</summary>
            <dl className="clauses">{Object.entries(state.clauses).sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
          </details>
        </section>
      </div>

      {!priced && lines}
      {call.status === "open" && systems}

      <Past replay={replay} busy={busy} onRun={() => run("replay", async () => setReplay(await send<Replay>("/api/replay")))} />
    </main>
  );
}

function Systems({ call, state }: { call: Call; state: State }) {
  return (
    <div className="two">
      <section className="panel">
        <h2>What the worker did</h2>
        {call.steps.length ? <ol>{call.steps.map((s, i) => <li key={i}>{s}</li>)}</ol> : <p>Nothing yet.</p>}
      </section>
      <section className="panel">
        <h2>Saved in the administrator's system</h2>
        <p>A separate database. The worker must look here to learn what was saved.</p>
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
  );
}

function Headline({ call }: { call: Call }) {
  const d = call.decision;
  const missing = d?.missing.map((m) => m.replace("_", " ")).join(", ");
  let title = "Shop is waiting for an answer";
  let text = "Press the button: the worker takes the claim from the shop's words, then checks it.";
  if (call.status !== "open") {
    title = call.number ? `${STATUS[call.status]}: ${call.number}` : STATUS[call.status];
    text = `The worker tells the shop: "${call.say}"`;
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
  const pays = priced ? "Contract pays" : "Would pay";
  return (
    <section className="panel">
      <h2>Repair lines{!priced && " (what each would pay on its own; the result is above)"}</h2>
      <div className="scroll"><table className="lines">
        <thead><tr><th>Part</th><th className="n">Shop asks</th><th className="n">{pays}</th><th className="n">Hours paid</th><th>Why</th></tr></thead>
        <tbody>
          {d.lines.map((l, i) => (
            <tr key={i} className={l.status}>
              <td><b>{l.name}</b><small>{l.status === "approved" ? "Covered" : "Not covered"}</small></td>
              <td className="n" data-label="Shop asks">{money(l.asked)}</td><td className="n" data-label={pays}>{money(l.paid)}</td>
              <td className="n" data-label="Hours paid">{l.hours_paid} of {l.hours}</td>
              <td>{l.why}. Clause {l.clause}.{l.notes.map((n) => <small key={n}>{n}</small>)}</td>
            </tr>
          ))}
        </tbody>
        {priced && <tfoot>
          <tr><td>Deductible</td><td /><td className="n" data-label="Taken off">-{money(d.deductible)}</td><td /><td>Once per visit</td></tr>
          <tr><td><b>Total</b></td><td className="n" data-label="Shop asks">{money(d.asked)}</td><td className="n" data-label="Contract pays"><b>{money(d.total)}</b></td><td /><td /></tr>
        </tfoot>}
      </table></div>
    </section>
  );
}

function Past({ replay, busy, onRun }: { replay: Replay | null; busy: string; onRun: () => void }) {
  const verdict = { same: "Same answer", amount: "Different amount", handed: "Not decided", wrong: "Opposite answer" };
  return (
    <section className="panel">
      <div className="row">
        <h2>Before it goes live: six calls that adjudicators already decided</h2>
        <button className="quiet" disabled={!!busy} onClick={onRun}>{busy === "replay" ? "Working" : "Replay past calls"}</button>
      </div>
      {!replay ? <p>The same worker runs over them, and its answers are set beside what people did.</p> : <>
        <p><b>{replay.summary.same} same, {replay.summary.amount} different amount, {replay.summary.handed} not decided, {replay.summary.wrong} opposite.</b> Calls read by a model: {replay.rows.filter((r) => r.source === "model").length} of {replay.rows.length}.</p>
        <div className="scroll"><table className="lines">
          <thead><tr><th>Call</th><th>Adjudicator</th><th>Worker</th><th>Result</th><th>Why</th></tr></thead>
          <tbody>{replay.rows.map((r) => (
            <tr key={r.id} className={r.verdict}>
              <td>{r.title}<details><summary>Show the call</summary>
                {r.said.map((s) => <small key={s}>{s}</small>)}
                {r.lines.length > 0 && <small><b>Worker's sum:</b> {r.lines.map((l) => `${l.name}, ${l.hours_paid} h and part, ${money(l.paid)}`).join("; ")}; less {money(r.deductible)} deductible.</small>}
              </details></td>
              <td data-label="Adjudicator">{RESULT[r.human]}{r.human === "authorize" && ` ${money(r.human_total)}`}</td>
              <td data-label="Worker">{r.worker === "ask" ? "Asks the shop" : RESULT[r.worker]}{r.worker === "authorize" && ` ${money(r.worker_total)}`}</td>
              <td data-label="Result"><b>{verdict[r.verdict]}</b>{r.difference ? <small>{r.difference < 0 ? "Worker pays less by " : "Worker pays more by "}{money(Math.abs(r.difference))}</small> : null}</td>
              <td>{r.why}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </>}
    </section>
  );
}
