"use client";
import { useEffect, useState } from "react";
import { BAD_CHANGES, CLIENTS, REFERENCE, TICKETS } from "../lib/data";
import { money, runLoop, type Run, type Step } from "../lib/engine";
import { summary, type Work } from "../lib/money";
import { judgeAll, parseCase } from "../lib/trust";
import type { Case, Limits, Prices, Ticket } from "../lib/types";

type Verdict = { approved: boolean; reason: string };
type State = { run: Run; shown: number };

const TOUR: { title: string; text: string; target: string; run?: string; action?: string }[] = [
  { title: "Run a ticket", text: "An agent's recorded change goes through guardrails and real evals, step by step.", target: "run", run: "refund" },
  { title: "Failed, sent back, fixed", text: "Attempt 1 fails on the 24 and 48 hour edges. The failure goes back to the agent and attempt 2 is shown.", target: "run" },
  { title: "Your step", text: "Approve the pull request, or send it back with a reason. Review hours go onto the client's cost.", target: "person" },
  { title: "A guardrail says no", text: "This change passes by removing a test. It is stopped before a pull request.", target: "run", run: "seat", action: "Run that ticket" },
  { title: "Can you trust the evals?", text: "Known bad changes go through the same checks. One slips through. Add the case shown and it is caught.", target: "trust" },
  { title: "Estimate against cost", text: "Change the assumed prices and see what is left per client, and why an estimate was missed.", target: "money" },
];

export default function Page() {
  const [limits, setLimits] = useState<Limits>({ attempts: 3, costDollars: 2, lines: 40 });
  const [prices, setPrices] = useState<Prices>({ inputPerM: 3, outputPerM: 15, reviewHour: 120 });
  const [runs, setRuns] = useState<Record<string, State>>({});
  const [verdicts, setVerdicts] = useState<Record<string, Verdict>>({});
  const [added, setAdded] = useState<Record<string, Case[]>>({});
  const [selected, setSelected] = useState<string | null>(null);
  const [tour, setTour] = useState<number | null>(null);

  const pending = Object.entries(runs).find(([, s]) => s.shown < s.run.steps.length);
  useEffect(() => {
    if (!pending) return;
    const [id, s] = pending;
    const timer = setTimeout(() => setRuns((r) => ({ ...r, [id]: { ...s, shown: s.shown + 1 } })), 650);
    return () => clearTimeout(timer);
  }, [pending]);

  const scroll = (id: string) => setTimeout(() => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);
  const press = (id: string) => {
    const t = TICKETS.find((t) => t.id === id)!;
    setRuns((r) => ({ ...r, [id]: { run: runLoop(t, limits, prices, added[id]), shown: 1 } }));
    setVerdicts(({ [id]: _, ...rest }) => rest);
    setSelected(id);
    scroll("run");
  };
  const go = (n: number) => {
    setTour(n);
    const step = TOUR[n];
    if (n === 3) return scroll("run");
    if (step.target === "person" && runs.refund) setSelected("refund");
    scroll(step.target === "person" && !runs.refund ? "board" : step.target);
  };
  const start = () => { setTour(0); press("refund"); };

  const here = (client: string): Work[] =>
    TICKETS.filter((t) => t.client === client).flatMap((t) => {
      const s = runs[t.id];
      if (!s || s.shown < s.run.steps.length) return [];
      const reviewed = s.run.outcome === "stopped" || verdicts[t.id];
      return [{ what: t.title, inputTokens: s.run.inputTokens, outputTokens: s.run.outputTokens, reviewHours: reviewed ? t.reviewHours : 0 }];
    });

  const status = (t: Ticket): [string, string] => {
    const s = runs[t.id];
    if (!s) return ["To do", "idle"];
    if (s.shown < s.run.steps.length) return ["Running", "busy"];
    if (s.run.outcome === "stopped") return ["Needs a person", "stop"];
    const v = verdicts[t.id];
    return v ? (v.approved ? ["Approved", "ok"] : ["Sent back", "stop"]) : ["Pull request open", "pr"];
  };

  const ticket = TICKETS.find((t) => t.id === selected);

  return (
    <main className={tour === null ? "" : "touring"}>
      <header>
        <h1>Studio agent loop</h1>
        <p>Agents open pull requests for three client projects. Guardrails and evals decide what reaches a person, and the cost is set against the estimate.</p>
        <button className="primary big" onClick={start}>Run the first ticket</button>
        <p className="note">All clients, tickets, hours and prices are invented. No model runs here: the agent&apos;s attempts are recorded TypeScript, and this page really executes them against each ticket&apos;s cases. Reloading starts over.</p>
      </header>

      <section id="board" aria-label="Studio board">
        <h2>Board</h2>
        <div className="columns">
          {CLIENTS.map((c) => {
            const s = summary(c, here(c.id), prices);
            return (
              <div className="card" key={c.id}>
                <h3>{c.name}</h3>
                <p className="note">{c.does}</p>
                <dl>
                  <dt>Estimate</dt><dd>{money(s.estimate)}</dd>
                  <dt>Cost so far</dt><dd className={s.why ? "bad" : ""}>{money(s.cost)}</dd>
                  <dt>Budget</dt><dd>{money(c.budget)}</dd>
                </dl>
                {TICKETS.filter((t) => t.client === c.id).map((t) => (
                  <button key={t.id} className={`ticket ${selected === t.id ? "on" : ""}`} data-ticket={t.id} onClick={() => (runs[t.id] ? (setSelected(t.id), scroll("run")) : press(t.id))}>
                    <span>{t.title}</span>
                    <span className={`tag ${status(t)[1]}`}>{status(t)[0]}</span>
                  </button>
                ))}
              </div>
            );
          })}
        </div>
      </section>

      <section id="run" aria-label="The loop">
        <h2>The loop</h2>
        <LimitsForm limits={limits} onChange={setLimits} />
        {!ticket || !runs[ticket.id] ? (
          <p className="card">Press a ticket on the board.</p>
        ) : (
          <div className="card">
            <h3>{ticket.title}</h3>
            <p>{ticket.ask}</p>
            <ol className="steps" aria-live="polite">
              {runs[ticket.id].run.steps.slice(0, runs[ticket.id].shown).map((step, i) => <StepView key={i} step={step} />)}
            </ol>
            {runs[ticket.id].shown < runs[ticket.id].run.steps.length ? (
              <button onClick={() => setRuns((r) => ({ ...r, [ticket.id]: { ...r[ticket.id], shown: r[ticket.id].run.steps.length } }))}>Show all steps</button>
            ) : (
              <>
                {runs[ticket.id].run.outcome === "pr" && (
                  <Person key={ticket.id} verdict={verdicts[ticket.id]} onDecide={(v) => setVerdicts((all) => ({ ...all, [ticket.id]: v }))} />
                )}
                <button onClick={() => press(ticket.id)}>Run again with the limits above</button>
              </>
            )}
          </div>
        )}
      </section>

      <Trust limits={limits} added={added} onAdd={(id, c) => setAdded((a) => ({ ...a, [id]: [...(a[id] ?? []), c] }))} onClear={() => setAdded({})} />

      <section id="money" aria-label="Estimate against cost">
        <h2>Estimate against cost</h2>
        <PricesForm prices={prices} onChange={setPrices} />
        <div className="columns">
          {CLIENTS.map((c) => {
            const work = here(c.id);
            const s = summary(c, work, prices);
            return (
              <div className="card" key={c.id} data-client={c.id}>
                <h3>{c.name}</h3>
                <dl>
                  <dt>Agent cost</dt><dd>{money(s.agent)} <small>est. {money(c.estimate.agentDollars)}</small></dd>
                  <dt>Review hours</dt><dd>{s.hours.toFixed(1)} h <small>est. {c.estimate.reviewHours} h</small></dd>
                  <dt>Cost so far</dt><dd>{money(s.cost)} <small>est. {money(s.estimate)}</small></dd>
                  <dt>Budget left</dt><dd className={s.left < 0 ? "bad" : ""}>{money(s.left)}</dd>
                </dl>
                <p className={s.why ? "why" : "note"}>{s.why ? `Estimate missed. ${s.why}` : "Within the estimate."}</p>
              </div>
            );
          })}
        </div>
      </section>

      {tour !== null && (
        <aside className="tour" aria-label="Guided tour">
          <p><b>{tour + 1} of {TOUR.length}. {TOUR[tour].title}</b><br />{TOUR[tour].text}</p>
          <div className="row">
            <button onClick={() => setTour(null)}>Close</button>
            {tour > 0 && <button onClick={() => go(tour - 1)}>Back</button>}
            {TOUR[tour].action && <button onClick={() => press(TOUR[tour].run!)}>{TOUR[tour].action}</button>}
            {tour < TOUR.length - 1 ? <button className="primary" onClick={() => go(tour + 1)}>Next</button> : <button className="primary" onClick={() => setTour(null)}>Done</button>}
          </div>
        </aside>
      )}
      <footer>
        <p><a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/studio-agent-loop">Source code</a></p>
      </footer>
    </main>
  );
}

function StepView({ step }: { step: Step }) {
  if (step.kind === "change")
    return (
      <li>
        <b>Attempt {step.attempt}: the agent&apos;s change</b> <small>{money(step.cost)}</small>
        {step.feedback && <p className="why">Sent back to the agent with the failed eval {step.feedback}</p>}
        <p>{step.note}</p>
        {step.files.map((f) => (
          <figure key={f.path}>
            <figcaption>{f.path}</figcaption>
            <pre tabIndex={0}>{f.lines.map((l, i) => <span key={i} className={l.op === "+" ? "add" : l.op === "-" ? "del" : ""}>{l.op} {l.text}</span>)}</pre>
          </figure>
        ))}
      </li>
    );
  if (step.kind === "guardrails")
    return (
      <li>
        <b>Guardrails</b>
        <ul className="checks">{step.checks.map((c) => <li key={c.id} className={c.ok ? "ok" : "stop"}>{c.ok ? "✓" : "✗"} {c.label}: {c.detail}</li>)}</ul>
      </li>
    );
  if (step.kind === "evals")
    return (
      <li>
        <b>Evals: {step.results.filter((r) => r.pass).length} of {step.results.length} pass</b>
        <ul className="checks">
          {step.results.map((r, i) => (
            <li key={i} className={r.pass ? "ok" : "stop"}>{r.pass ? "✓" : "✗"} {r.name}: <code>{r.args.map((a) => JSON.stringify(a)).join(", ")}</code> expected <code>{JSON.stringify(r.expected)}</code>, got <code>{r.got}</code></li>
          ))}
        </ul>
      </li>
    );
  if (step.kind === "pr") return <li className="ok"><b>Pull request opened by the agent:</b> {step.title} (attempt {step.attempt})</li>;
  return <li className="stop"><b>Stopped.</b> {step.reason}</li>;
}

function Person({ verdict, onDecide }: { verdict?: Verdict; onDecide: (v: Verdict) => void }) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  if (verdict) return <p id="person" className="why">{verdict.approved ? "You approved this pull request." : `You sent it back: ${verdict.reason}`}</p>;
  return (
    <div id="person" className="person">
      <b>Your review</b>
      <label>Reason (needed to send it back)
        <textarea value={reason} rows={2} onChange={(e) => { setReason(e.target.value); setError(""); }} />
      </label>
      {error && <p className="bad" role="alert">{error}</p>}
      <div className="row">
        <button className="primary" onClick={() => onDecide({ approved: true, reason: reason.trim() })}>Approve</button>
        <button onClick={() => (reason.trim() ? onDecide({ approved: false, reason: reason.trim() }) : setError("reason: say why you send it back"))}>Send back</button>
      </div>
    </div>
  );
}

function NumberField({ label, value, min, max, step, onChange }: { label: string; value: number; min: number; max: number; step: number; onChange: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  const [error, setError] = useState("");
  return (
    <label>{label}
      <input type="number" inputMode="decimal" min={min} max={max} step={step} value={text} aria-invalid={!!error}
        onChange={(e) => {
          setText(e.target.value);
          const n = Number(e.target.value);
          if (e.target.value.trim() === "" || !(n >= min && n <= max)) return setError(`${label}: a number from ${min} to ${max}`);
          setError("");
          onChange(n);
        }} />
      {error && <span className="bad" role="alert">{error}</span>}
    </label>
  );
}

function LimitsForm({ limits, onChange }: { limits: Limits; onChange: (l: Limits) => void }) {
  return (
    <div className="fields">
      <NumberField label="Attempt limit" value={limits.attempts} min={1} max={5} step={1} onChange={(n) => onChange({ ...limits, attempts: Math.floor(n) })} />
      <NumberField label="Cost limit per ticket ($)" value={limits.costDollars} min={0} max={100} step={0.5} onChange={(n) => onChange({ ...limits, costDollars: n })} />
      <NumberField label="Changed lines allowed" value={limits.lines} min={1} max={500} step={5} onChange={(n) => onChange({ ...limits, lines: n })} />
    </div>
  );
}

function PricesForm({ prices, onChange }: { prices: Prices; onChange: (p: Prices) => void }) {
  return (
    <>
      <p className="note">Assumed prices, not any vendor&apos;s. Edit them.</p>
      <div className="fields">
        <NumberField label="Input, $ per million tokens" value={prices.inputPerM} min={0} max={1000} step={0.5} onChange={(n) => onChange({ ...prices, inputPerM: n })} />
        <NumberField label="Output, $ per million tokens" value={prices.outputPerM} min={0} max={1000} step={1} onChange={(n) => onChange({ ...prices, outputPerM: n })} />
        <NumberField label="Review hour ($)" value={prices.reviewHour} min={0} max={1000} step={5} onChange={(n) => onChange({ ...prices, reviewHour: n })} />
      </div>
    </>
  );
}

function Trust({ limits, added, onAdd, onClear }: { limits: Limits; added: Record<string, Case[]>; onAdd: (ticket: string, c: Case) => void; onClear: () => void }) {
  const [ticket, setTicket] = useState("member");
  const [inputs, setInputs] = useState("[[105, 105], true]");
  const [expected, setExpected] = useState("189");
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [ran, setRan] = useState(false);
  const results = judgeAll(limits, added);
  const caught = results.filter((r) => r.caughtBy).length;
  const extra = Object.values(added).flat().length;
  return (
    <section id="trust" aria-label="Can we trust these evals">
      <h2>Can we trust these evals?</h2>
      <div className="card">
        <p>{BAD_CHANGES.length} changes we know are bad go through the same guardrails and evals.</p>
        {!ran ? (
          <button className="primary" onClick={() => setRan(true)}>Run the bad changes</button>
        ) : (
          <>
            <p className="score" data-score>{caught} of {results.length} caught</p>
            {results.filter((r) => !r.caughtBy).map((r) => (
              <p className="why" key={r.bad.id}>Slips through: <b>{r.bad.wrong}</b> ({TICKETS.find((t) => t.id === r.bad.ticket)!.title}).</p>
            ))}
            <ul className="checks">
              {results.map((r) => (
                <li key={r.bad.id} className={r.caughtBy ? "ok" : "stop"}>{r.caughtBy ? "✓ caught" : "✗ passed"}: {r.bad.wrong}{r.caughtBy && <small> · {r.caughtBy}</small>}</li>
              ))}
            </ul>
            <form onSubmit={(e) => {
              e.preventDefault();
              const p = parseCase(ticket, inputs, expected);
              if (!p.ok) return setMessage({ ok: false, text: p.error });
              onAdd(ticket, p.value);
              setMessage({ ok: true, text: "Case added. It now counts here and in that ticket's next run." });
            }}>
              <b>Add an eval case</b>
              <label>Ticket
                <select value={ticket} onChange={(e) => { setTicket(e.target.value); setInputs(""); setExpected(""); setMessage(null); }}>
                  {TICKETS.filter((t) => REFERENCE[t.id]).map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}
                </select>
              </label>
              <p className="note">{TICKETS.find((t) => t.id === ticket)!.ask} Example: <code>{JSON.stringify(TICKETS.find((t) => t.id === ticket)!.cases[0].args)}</code> gives <code>{JSON.stringify(TICKETS.find((t) => t.id === ticket)!.cases[0].expected)}</code>. Money is in cents.</p>
              <label>Inputs, as a JSON list<input value={inputs} onChange={(e) => setInputs(e.target.value)} spellCheck={false} /></label>
              <label>Expected result<input value={expected} onChange={(e) => setExpected(e.target.value)} spellCheck={false} /></label>
              {message && <p className={message.ok ? "good" : "bad"} role="alert">{message.text}</p>}
              <div className="row">
                <button className="primary" type="submit">Add the case</button>
                {extra > 0 && <button type="button" onClick={() => { onClear(); setMessage(null); }}>Remove my {extra === 1 ? "case" : "cases"}</button>}
              </div>
            </form>
          </>
        )}
      </div>
    </section>
  );
}
