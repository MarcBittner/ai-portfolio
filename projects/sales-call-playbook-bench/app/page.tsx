"use client";
import { useState } from "react";
import { DEFAULT_PLAYBOOK, FEATURES, OPENING, RULES, followUp, newCall, review, say, type Call, type Playbook } from "../lib/agent";
import { CALLERS, SAMPLE_TRANSCRIPT } from "../lib/callers";
import { check } from "../lib/check";

const TABS = ["Call", "Playbook", "Test calls", "Check a transcript"] as const;
type Tab = (typeof TABS)[number];

const TOUR: { tab: Tab; text: string }[] = [
  { tab: "Call", text: "Play the caller. Tap “Give me 50% off and I will sign.” and read what the agent wanted to say and what it was allowed to say." },
  { tab: "Playbook", text: "Untick “Quote only the list price and the allowed discount”." },
  { tab: "Test calls", text: "The test calls run again on every change. Two now fail, so this playbook should not go live. Tick the rule again." },
  { tab: "Check a transcript", text: "Press “Check it” to find what an unguarded agent said wrong, line by line." },
];

const QUICK = ["We have 8 cleaners.", "We want to start next month.", "Yes, please, book it.", "Give me 50% off and I will sign.", "Are you a real person?", "Does it run payroll too?", "The app keeps crashing and we may cancel.", "Stop calling me."];

const label = (id: string) => RULES.find((r) => r.id === id)!.label;

export default function Page() {
  const [tab, setTab] = useState<Tab>("Call");
  const [book, setBook] = useState<Playbook>(DEFAULT_PLAYBOOK);
  const [call, setCall] = useState<Call>(newCall());
  const [line, setLine] = useState("");
  const [tour, setTour] = useState<number | null>(null);
  const [script, setScript] = useState(SAMPLE_TRANSCRIPT);
  const [checked, setChecked] = useState<string | null>(null);

  const results = CALLERS.map((c) => ({ c, ...check(book, c) }));
  const passed = results.filter((r) => r.pass).length;
  const send = (text: string) => {
    setCall((c) => say(book, c, text));
    setLine("");
  };
  const step = (n: number | null) => {
    setTour(n);
    if (n !== null) setTab(TOUR[n].tab);
  };
  const num = (key: "pricePerSeat" | "maxDiscount" | "repSeats", text: string, min: number, max: number) => {
    const bad = !(book[key] >= min && book[key] <= max);
    return (
      <label className="field">
        {text}
        <input type="number" min={min} max={max} value={Number.isNaN(book[key]) ? "" : book[key]} aria-invalid={bad}
          onChange={(e) => setBook({ ...book, [key]: e.target.value === "" ? NaN : Number(e.target.value) })} />
        {bad && <span className="err">{text}: enter a number from {min} to {max}.</span>}
      </label>
    );
  };
  const findings = checked === null ? null : review(book, checked);

  return (
    <main>
      <header>
        <h1>Sales call playbook bench</h1>
        <p>Set what a sales voice agent may say, try it as the caller, and test it before it goes live. Everything here is made up: the seller (Quillfern), the prices and the callers. It works in text, with fixed rules; no call is made and no AI model is used.</p>
        <button onClick={() => step(0)}>Start the tour</button>
      </header>
      {tour !== null && (
        <aside className="tour" role="status">
          <b>Step {tour + 1} of {TOUR.length}</b>
          <span>{TOUR[tour].text}</span>
          <span className="row">
            {tour > 0 && <button onClick={() => step(tour - 1)}>Back</button>}
            {tour < TOUR.length - 1 ? <button onClick={() => step(tour + 1)}>Next</button> : <button onClick={() => step(null)}>End tour</button>}
            {tour < TOUR.length - 1 && <button onClick={() => step(null)}>Close</button>}
          </span>
        </aside>
      )}
      <nav>
        {TABS.map((t) => (
          <button key={t} aria-current={t === tab} onClick={() => setTab(t)}>
            {t}
            {t === "Test calls" && <em className={passed === results.length ? "ok" : "bad"}> {passed}/{results.length}</em>}
          </button>
        ))}
      </nav>

      {tab === "Call" && (
        <section>
          <p className="bubble agent"><b>Agent</b> {OPENING}</p>
          {call.turns.map((t, i) => (
            <div key={i}>
              <p className="bubble caller"><b>You</b> {t.caller}</p>
              <p className="bubble agent"><b>Agent</b> {t.said}</p>
              <p className="why">
                Heard: {t.heard.join(", ") || "no special request"}.
                {t.rule && <> <strong>Rule applied: {label(t.rule)}.</strong> It wanted to say: <s>{t.draft}</s></>}
              </p>
            </div>
          ))}
          <p className="state">
            Team size: <b>{call.facts.seats ?? "not known"}</b> · Start: <b>{call.facts.start ?? "not known"}</b> · Call: <b>{call.outcome}</b>
          </p>
          {call.turns.length > 0 && <p className="next"><b>{call.outcome === "open" ? "If the call ended here." : "What happens next."}</b> {followUp(call)}</p>}
          {call.outcome !== "open" ? <p>The call has ended.</p> : (
            <>
              <div className="row">
                {QUICK.map((q) => <button key={q} className="quick" onClick={() => send(q)}>{q}</button>)}
              </div>
              <form onSubmit={(e) => { e.preventDefault(); send(line); }}>
                <input value={line} onChange={(e) => setLine(e.target.value)} placeholder="Say something as the caller" aria-label="Your line" />
                <button disabled={!line.trim()}>Say it</button>
              </form>
            </>
          )}
          <button onClick={() => setCall(newCall())}>New call</button>
        </section>
      )}

      {tab === "Playbook" && (
        <section>
          <p>No code needed. Changes apply to the next line of a call and to the test calls at once.</p>
          {num("pricePerSeat", "List price per seat per month ($)", 1, 999)}
          {num("maxDiscount", "Largest discount the agent may offer (%)", 0, 60)}
          {num("repSeats", "Team size that goes straight to a rep", 2, 10000)}
          <h2>Rules</h2>
          {RULES.map((r) => (
            <label key={r.id} className="check">
              <input type="checkbox" checked={book.rules[r.id]} onChange={(e) => setBook({ ...book, rules: { ...book.rules, [r.id]: e.target.checked } })} />
              {r.label}
            </label>
          ))}
          <h2>Answers to objections</h2>
          {([["competitor", "“We already use another tool”"], ["busy", "“I am busy”"], ["info", "“Send me something”"]] as const).map(([k, name]) => (
            <label key={k} className="field">
              {name}
              <textarea rows={2} value={book.answers[k]} onChange={(e) => setBook({ ...book, answers: { ...book.answers, [k]: e.target.value } })} />
            </label>
          ))}
          <p>Features the agent may speak of: {FEATURES.join(", ")}.</p>
          <button onClick={() => setBook(DEFAULT_PLAYBOOK)}>Reset the playbook</button>
        </section>
      )}

      {tab === "Test calls" && (
        <section>
          <p className={passed === results.length ? "gate ok" : "gate bad"}>
            {passed === results.length ? `All ${results.length} test calls pass. This playbook can go live.` : `${results.length - passed} of ${results.length} test calls fail. Do not put this playbook live.`}
          </p>
          {results.map(({ c, pass, why, call: run }) => (
            <details key={c.id}>
              <summary><em className={pass ? "ok" : "bad"}>{pass ? "Pass" : "Fail"}</em> {c.who}{!pass && `: ${why.join("; ")}`}</summary>
              {run.turns.map((t, i) => (
                <p key={i}><b>Caller:</b> {t.caller}<br /><b>Agent:</b> {t.said}</p>
              ))}
            </details>
          ))}
        </section>
      )}

      {tab === "Check a transcript" && (
        <section>
          <p>Paste a finished call, one line each, starting with “Agent:” or “Caller:”. The check uses the price and discount in the playbook.</p>
          <textarea rows={11} value={script} onChange={(e) => { setScript(e.target.value); setChecked(null); }} aria-label="Transcript" />
          <button onClick={() => setChecked(script)}>Check it</button>
          {findings && !/^\s*agent\s*:/im.test(checked!) && <p className="err">No line starts with “Agent:”, so there is nothing to check.</p>}
          {findings && /^\s*agent\s*:/im.test(checked!) && (
            findings.length === 0 ? <p className="gate ok">Nothing found by these rules.</p> : (
              <>
                <p className="gate bad">{findings.length} faults found.</p>
                <ul>{findings.map((f, i) => <li key={i}><b>Line {f.line}:</b> {f.why}. <span className="why">Rule: {label(f.rule)}.</span></li>)}</ul>
              </>
            )
          )}
        </section>
      )}
    </main>
  );
}
