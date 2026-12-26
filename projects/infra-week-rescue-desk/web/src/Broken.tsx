import { useState } from "react";
import type { Answer, Missed, Taken } from "./types";
import { KIND } from "./view";

export function Broken({ answer, notice, setNotice }: { answer: Answer; notice: number; setNotice: (n: number) => void }) {
  return (
    <section>
      <h2>Dates that break, and why</h2>
      {answer.missed.length === 0 && <p>None. Every date is held by the plan below.</p>}
      {answer.missed.map((m) => <One key={m.id} m={m} answer={answer} />)}
      {answer.missed.length > 0 && (
        <label>A request for more time needs <select value={notice} onChange={(e) => setNotice(Number(e.target.value))}>
          {[0, 1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
        </select> working days before the date</label>
      )}
    </section>
  );
}

function One({ m, answer }: { m: Missed; answer: Answer }) {
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState("");
  const job = answer.week.jobs.find((j) => j.id === m.id)!;
  const at = answer.places[m.id];
  return (
    <article className="miss">
      <h3>{m.id}: {job.name}</h3>
      <p><span className={`tag ${job.kind}`}>{KIND[job.kind]}</span> Due <b>{job.due}</b>. {at ? <>New slot: {at.block}, {at.person}.</> : <>No slot this week.</>}</p>
      <ul>{m.why.map((w) => <li key={w.slot + w.person}>{w.slot && <b>{w.slot}, {w.person}: </b>}{w.text}</li>)}</ul>
      <p className={m.too_late ? "late" : ""}>{m.too_late ? "The day to ask for more time has passed: call today." : `If no step saves it, ask for more time by ${m.ask_by}.`}</p>
      <button className="quiet" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Close the request" : "Write the request"}</button>
      {open && (
        <div>
          <pre>{m.request}</pre>
          <button className="quiet" onClick={() => navigator.clipboard?.writeText(m.request).then(() => setCopied("Copied."), () => setCopied("Select the text to copy it."))
            ?? setCopied("Select the text to copy it.")}>Copy the text</button> <span role="status">{copied}</span>
        </div>
      )}
    </article>
  );
}

export function Steps({ answer, taken, busy, setTaken }: { answer: Answer; taken: Taken[]; busy: boolean; setTaken: (t: Taken[]) => void }) {
  const good = answer.tried.filter((t) => t.helps);
  const rest = answer.tried.filter((t) => !t.helps);
  return (
    <section>
      <h2>Single steps that save a date</h2>
      {taken.length > 0 && (
        <ul className="taken">{taken.map((t, i) => (
          <li key={i}>Taken: <b>{t.title}</b> <button className="link" disabled={busy} onClick={() => setTaken(taken.filter((_, k) => k !== i))}>Undo</button></li>
        ))}</ul>
      )}
      {answer.missed.length > 0 && <p>The week was planned again with each of {answer.tried.length} steps. {good.length === 0 ? "None saves a date on its own. Ask for more time." : `${good.length} of them ${good.length === 1 ? "helps" : "help"}.`}</p>}
      {good.map((t) => (
        <article key={t.title} className="step">
          <h3>{t.title}</h3>
          <p>Saves <b>{t.saves.join(", ")}</b>.{t.loses.length > 0 && <> Breaks <b>{t.loses.join(", ")}</b> instead, which counts less.</>} {t.price}</p>
          <button disabled={busy || taken.length >= 8} onClick={() => setTaken([...taken, { step: t.step, title: t.title }])}>Take this step</button>
        </article>
      ))}
      {rest.length > 0 && (
        <details><summary>{rest.length} steps that save nothing</summary><ul>{rest.map((t) => <li key={t.title}>{t.title}</li>)}</ul></details>
      )}
      {answer.tried.some((t) => !t.proven) && <p className="hint">Some of these searches stopped at their time limit, so a step may save more than it says.</p>}
      {answer.untried > 0 && <p className="hint">{answer.untried} more steps were not tried: this week is too large for the time allowed.</p>}
    </section>
  );
}
