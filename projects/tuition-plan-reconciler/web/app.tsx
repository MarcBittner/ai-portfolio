import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Proposal } from "../src/explain.ts";
import type { Action, Difference, reconcile } from "../src/reconcile.ts";
import type { evaluate } from "../src/evaluate.ts";
import type { runScenario, Scenario } from "../src/scenarios.ts";

type Run = NonNullable<Awaited<ReturnType<typeof runScenario>>>["result"];
type Day = Awaited<ReturnType<typeof reconcile>>;
type Report = Awaited<ReturnType<typeof evaluate>>;
type Answer = Proposal & { gate: { allowed: boolean; why: string }; error?: string };

const money = (c: number) => `${c < 0 ? "-" : ""}$${(Math.abs(c) / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const get = async <T,>(url: string): Promise<T> => (await fetch(url)).json();
const post = async <T,>(url: string, body: unknown): Promise<T> =>
  (await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) })).json();

const ACTION_BUTTON: Record<Action, string> = {
  replay_event: "Approve: replay the processor event",
  post_to_school: "Approve: post to the school system",
  no_action: "Nothing to change",
  escalate: "Approve: send to a person",
};

function Payments() {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [current, setCurrent] = useState("retried-webhook");
  const [safe, setSafe] = useState(true);
  const [run, setRun] = useState<Run | null>(null);
  useEffect(() => void get<Scenario[]>("/api/scenarios").then(setScenarios), []);
  useEffect(() => void post<Run>("/api/run", { scenario: current, safe }).then(setRun), [current, safe]);
  const stat = (id: string, label: string, got: string, want: string) => (
    <div className="stat">
      {label}
      <b id={id} className={got === want ? "ok" : "bad"}>{got}</b>
      <span className="small">should be {want}</span>
    </div>
  );
  return (
    <section>
      <h2>1. The student pays. Something goes wrong.</h2>
      <p className="small">Maya R. owes {money(212500)}, payment 2 of 4 on her fall tuition plan. Pick a failure.</p>
      <div className="card">
        <div className="row">
          {scenarios.map((s) => (
            <button key={s.id} data-scenario={s.id} className={s.id === current ? "on" : ""} onClick={() => setCurrent(s.id)}>{s.title}</button>
          ))}
        </div>
        <p>{scenarios.find((s) => s.id === current)?.story}</p>
        <label><input type="checkbox" id="safe" checked={safe} onChange={(e) => setSafe(e.target.checked)} /> Protections on</label>
        {run && run.id === current && run.safe === safe && (
          <>
            <div className="stats">
              {stat("charges", "Times the card was charged", String(run.actual.charges), String(run.expected.charges))}
              {stat("posted", "Paid on her account", money(run.actual.posted_cents), money(run.expected.posted_cents))}
              {stat("status", "Installment shows", run.actual.status, run.expected.status)}
            </div>
            <div id="verdict" className={"verdict " + (run.correct ? "ok" : "bad")}>{run.correct ? "Account is correct." : "Account is wrong."}</div>
            <div className="scroll">
              <table>
                <tbody>
                  {run.trace.map((t, i) => (
                    <tr key={i}><td>{t.actor}</td><td>{t.event}</td><td className="small">{t.detail}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </section>
  );
}

function Reconciliation() {
  const [day, setDay] = useState<Day | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState("");
  useEffect(() => void get<Day>("/api/reconciliation").then(setDay), []);
  if (!day) return <p>Loading…</p>;
  const difference = day.differences.find((d) => d.key === selected);

  const explain = async (d: Difference) => {
    setSelected(d.key);
    setAnswer(null);
    setDone("");
    setBusy(true);
    const a = await post<Answer>("/api/explain", { key: d.key, model: true });
    setBusy(false);
    setAnswer(a);
  };
  const approve = async (action: Action) => {
    const r = await post<{ applied: boolean; why: string; reconciliation: Day }>("/api/approve", { key: selected, action });
    setDay(r.reconciliation);
    setDone(r.applied ? `Done: ${r.why}.` : `Not run: ${r.why}.`);
    setAnswer(null);
  };
  const reset = async () => {
    setDay(await post<Day>("/api/reset-day", {}));
    setSelected(null);
    setAnswer(null);
    setDone("");
  };
  const tick = (v: boolean) => (v ? "✓" : "—");

  return (
    <section>
      <h2>2. End of day: the bank and the school do not agree</h2>
      <p className="small">Every difference gets a named cause, worked out by code from four records. Press Explain and a model writes it up for the finance office and proposes a fix. Nothing changes until you approve. Problems pull in both directions, so the difference can grow when you fix one; the unexplained part stays at zero.</p>
      <div className="card">
        <div className="stats">
          <div className="stat">School system says<b id="school">{money(day.school_cents)}</b></div>
          <div className="stat">Bank received<b id="bank">{money(day.bank_cents)}</b></div>
          <div className="stat">Difference<b id="gap">{money(day.gap_cents)}</b></div>
          <div className="stat">Unexplained<b id="unexplained" className={day.unexplained_cents === 0 ? "ok" : "bad"}>{money(day.unexplained_cents)}</b></div>
        </div>
        <div className="scroll">
          <table id="differences">
            <thead>
              <tr><th>Cause</th><th>Student</th><th>Effect</th><th>Processor</th><th>Bank</th><th>Ledger</th><th>School</th><th /></tr>
            </thead>
            <tbody>
              {day.differences.map((d) => (
                <tr key={d.key} data-cause={d.cause} className={d.key === selected ? "sel" : ""}>
                  <td>{d.title}{d.escalated && <span className="small"> · sent to a person</span>}</td>
                  <td>{d.student}</td>
                  <td>{money(d.effect_cents)}</td>
                  <td>{tick(d.seen.processor)}</td>
                  <td>{tick(d.seen.bank)}</td>
                  <td>{d.cause === "processor_fees" ? "" : tick(d.seen.ledger)}</td>
                  <td>{d.cause === "processor_fees" ? "" : tick(d.seen.school)}</td>
                  <td><button disabled={busy} onClick={() => explain(d)}>Explain</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {busy && <div className="panel">Asking the model… the free model runs on a small CPU and can take half a minute.</div>}
        {answer && difference && (
          <div className="panel" id="answer">
            <div>{answer.note}</div>
            <div className="small">
              Answered by {answer.source}.{answer.note_replaced && " The model's own note did not match the record, so the standard note is shown."}
            </div>
            <div className="small">Check: {answer.gate.allowed ? "allowed" : "blocked"}, {answer.gate.why}.</div>
            <div className="row" style={{ marginTop: 8 }}>
              {answer.gate.allowed && answer.action !== "no_action" && <button className="primary" id="approve" onClick={() => approve(answer.action)}>{ACTION_BUTTON[answer.action]}</button>}
              {!answer.gate.allowed && difference.fix !== "no_action" && <button className="primary" id="approve" onClick={() => approve(difference.fix)}>{ACTION_BUTTON[difference.fix]}</button>}
            </div>
          </div>
        )}
        {done && <div className="panel" id="done">{done}</div>}
        <p><span className="small">{day.matched} payments match across all records. </span><button onClick={reset}>Reset the day</button></p>
      </div>
    </section>
  );
}

function Checks() {
  const [r, setR] = useState<Report | null>(null);
  useEffect(() => void get<Report>("/api/eval").then(setR), []);
  if (!r) return null;
  return (
    <section>
      <h2>3. The checks a change has to pass</h2>
      <p className="small">Run when this server started. The same checks run in the test suite, so a change written by a person or a coding agent cannot quietly bring back a double charge.</p>
      <div className="card scroll">
        <table>
          <thead><tr><th>Failure</th><th>Protections on</th><th>Protections off</th></tr></thead>
          <tbody>
            {r.rows.map((row) => (
              <tr key={row.title}>
                <td>{row.title}</td>
                <td className={row.protected ? "ok" : "bad"}>{row.protected ? "correct" : "wrong"}</td>
                <td className={row.unprotected ? "ok" : "bad"}>{row.unprotected ? "correct" : "wrong"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p id="random"><b>{r.random.balanced} of {r.random.runs}</b> random runs (events repeated, renumbered and shuffled) ended with the right balance.</p>
      </div>
    </section>
  );
}

createRoot(document.getElementById("root")!).render(
  <>
    <h1>Charge tuition once, explain every cent</h1>
    <p>A student payment plan service. A retried webhook never charges or posts twice, and the daily reconciliation accounts for every difference between the bank and the school. All data is made up; the payment processor, bank and school system are simulated.</p>
    <Payments />
    <Reconciliation />
    <Checks />
    <p><a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/tuition-plan-reconciler#technical-details">Code and technical details</a></p>
  </>,
);
