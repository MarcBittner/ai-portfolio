import { useEffect, useRef, useState } from "react";
import { makePlan } from "./plan";
import { NumberField } from "./parts";
import { factsFor, type State } from "./store";
import type { Finding } from "./types";

interface Entry { task: string; text: string }
export interface Note { source: "model" | "rules"; why: string; opening: string; works: Entry[]; not_yet: Entry[]; next: string; money: string; text: string; for: string }

export function NotePage({ state, findings, set, note, setNote }: {
  state: State; findings: Finding[]; set: (s: Partial<State>) => void; note: Note | null; setNote: (n: Note) => void;
}) {
  const plan = makePlan(findings, state.plan);
  const facts = JSON.stringify(factsFor(findings, plan, state.money));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState("");
  const running = useRef<AbortController | null>(null);
  useEffect(() => () => running.current?.abort(), []);

  async function write() {
    if (busy) return;
    setBusy(true);
    setError("");
    setCopied("");
    const stop = new AbortController();
    running.current = stop;
    const timer = setTimeout(() => stop.abort(), 40_000);
    try {
      const r = await fetch("/api/note", { method: "POST", headers: { "content-type": "application/json" }, body: facts, signal: stop.signal });
      if (!r.ok) throw new Error();
      setNote({ ...(await r.json()), for: facts });
    } catch {
      setError("The note could not be fetched. Your numbers are safe on this page. Press the button again.");
    } finally {
      clearTimeout(timer);
      setBusy(false);
    }
  }
  const copy = () => navigator.clipboard.writeText(note!.text).then(() => setCopied("Copied."), () => setCopied("Copying is blocked here. Select the text instead."));
  const money = (p: Partial<State["money"]>) => set({ money: { ...state.money, ...p } });

  return (
    <>
      <h1>A note your leaders can act on</h1>
      <p className="lead">What works, what you do not count, what happens next, and whether the seats pay for themselves.</p>
      <fieldset className="bar">
        <legend>For the cost line</legend>
        <NumberField label="Cost of one working hour" unit="dollars" limit="rate" value={state.money.rate} onChange={(rate) => money({ rate })} />
        <NumberField label="Assistant seats you pay for" unit="seats" limit="seats" value={state.money.seats} onChange={(seats) => money({ seats })} />
        <NumberField label="Price of a seat for four weeks" unit="dollars" limit="seatPrice" value={state.money.seatPrice} onChange={(seatPrice) => money({ seatPrice })} />
      </fieldset>
      <p className="actions">
        <button onClick={write} disabled={busy || plan.overspend > 0}>{busy ? "Writing…" : note ? "Write it again" : "Write the note"}</button>
        <small>Sends totals, averages and the names of work and teams to this app’s server, and to the model if one is connected. The work log stays in your browser.</small>
      </p>
      {plan.overspend > 0 && <p className="warn">Your plan needs more hours than you have. <a href="#/plan">Correct the plan</a> first.</p>}
      <div aria-live="polite">
        {error && <p className="warn" role="alert">{error}</p>}
        {note && note.for !== facts && <p className="warn">Your numbers changed after this note was written. Press “Write it again”.</p>}
        {note && (
          <article className="paper">
            <p className={`source ${note.source}`}><b>{note.source === "model" ? "Written by a model, checked by code" : "Written by fixed rules, no model"}</b><br />{note.why}</p>
            <p>{note.opening}</p>
            {note.works.length > 0 && <><h2>What works</h2><ul>{note.works.map((x) => <li key={x.task}><b>{x.task}.</b> {x.text}</li>)}</ul></>}
            {note.not_yet.length > 0 && <><h2>What we do not count</h2><ul>{note.not_yet.map((x) => <li key={x.task}><b>{x.task}.</b> {x.text}</li>)}</ul></>}
            <h2>Next four weeks</h2><p>{note.next}</p>
            <h2>Cost</h2><p>{note.money}</p>
            <button className="second" onClick={copy}>Copy the note</button> <small>{copied}</small>
          </article>
        )}
      </div>
    </>
  );
}
