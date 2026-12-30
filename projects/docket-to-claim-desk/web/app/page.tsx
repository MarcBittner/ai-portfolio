"use client";

import { useEffect, useState } from "react";
import { buildClaim, payDays, readMessage, type Checked, type Docket, type Draft, type Line } from "../lib/claim";
import { dockets as seedDockets, lines as seedLines, rates, sampleMessage } from "../lib/data";

const money = (cents: number) => (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
const day = (iso: string) => new Date(iso + "T12:00:00Z").toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", timeZone: "UTC" });

const TOUR = [
  { id: "dockets", text: "These are one month's field dockets from a made-up job: who worked, how long, and how much got built." },
  { id: "claim", text: "Press Build claim. Every docket is checked before a dollar of it is billed to the client." },
  { id: "holds", text: "Held dockets say why. Fix one (sign it, pick its line, drop a double entry) and the totals move at once." },
  { id: "pay", text: "The same dockets drive pay. Days paid but not yet billable are marked: that is cash going out with nothing coming back." },
  { id: "message", text: "A foreman's text message becomes a docket. Anything it does not say is asked for, not guessed." },
];

export default function Page() {
  const [lines, setLines] = useState<Line[]>(seedLines);
  const [dockets, setDockets] = useState<Docket[]>(seedDockets);
  const [built, setBuilt] = useState(false);
  const [text, setText] = useState(sampleMessage);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [note, setNote] = useState("");
  const [step, setStep] = useState<number | null>(null);

  const claim = buildClaim(lines, dockets);
  const pay = payDays(dockets, rates, claim);
  const holds = claim.checked.filter((c) => c.hold);

  useEffect(() => {
    if (step !== null) document.getElementById(TOUR[step].id)?.scrollIntoView({ block: "start" });
  }, [step]);

  const lit = (id: string) => (step !== null && TOUR[step].id === id ? "lit" : "");
  const change = (id: string, patch: Partial<Docket>) => setDockets((all) => all.map((d) => (d.id === id ? { ...d, ...patch } : d)));
  const lineOf = (id: string | null) => lines.find((l) => l.id === id);

  function variation(c: Checked) {
    setLines((all) => all.map((l) => (l.id === c.docket.lineId ? { ...l, scheduled: l.scheduled + c.overQty } : l)));
  }

  function addDraft() {
    if (!draft || draft.missing.length) return;
    const id = `FD-${110 + dockets.length - seedDockets.length}`;
    setDockets((all) => [...all, { id, date: draft.date!, crew: draft.crew!, lineId: draft.lineId, qty: draft.qty!, unit: draft.unit!, signedBy: draft.signedBy, workers: draft.workers }]);
    setNote(`Added ${id}. It is in the list, the claim and the pay sheet.`);
    setDraft(null);
  }

  function reason(c: Checked) {
    const line = lineOf(c.docket.lineId);
    if (c.hold === "unsigned") return "No site signature, so the client can refuse it.";
    if (c.hold === "duplicate") return "Same day, crew, line and quantity as an earlier docket.";
    if (c.hold === "no-line") return "Not matched to a line on the schedule of values.";
    if (c.hold === "wrong-unit") return `Entered in ${c.docket.unit}, but ${line?.name} is priced per ${line?.unit}.`;
    return `${c.overQty} ${c.docket.unit} is past the scheduled quantity and needs a variation order. ${c.claimQty} ${c.docket.unit} is claimed.`;
  }

  return (
    <main>
      <h1>Docket to claim desk</h1>
      <p>Turn a month of field dockets into a progress claim and a pay sheet, and see what is stuck before the client does.</p>
      <p className="mute">All data is made up: job, people, rates and pay rules. Nothing you type leaves your browser.</p>
      <div className="row">
        <button onClick={() => setStep(0)}>Guided tour</button>
        <button onClick={() => { setLines(seedLines); setDockets(seedDockets); setBuilt(false); setDraft(null); setNote(""); setText(sampleMessage); }}>Start again</button>
      </div>

      <section id="dockets" className={lit("dockets")}>
        <h2>Field dockets, December ({dockets.filter((d) => !d.excluded).length})</h2>
        <ul className="items">
          {dockets.filter((d) => !d.excluded).map((d) => (
            <li key={d.id}>
              <b>{d.id}</b> {day(d.date)}, crew {d.crew}: {d.qty} {d.unit} {lineOf(d.lineId)?.name ?? "(no line)"}
              <br />
              <small>{d.workers.map((w) => `${w.name} ${w.hours} h`).join(", ") || "no hours"} · {d.signedBy ? `signed ${d.signedBy}` : "not signed"}</small>
            </li>
          ))}
        </ul>
      </section>

      <section id="claim" className={lit("claim")}>
        <h2>Progress claim</h2>
        <button className="main" onClick={() => setBuilt(true)}>Build claim</button>
        {built && (
          <>
            <div className="totals" style={{ marginTop: 10 }}>
              <div>Work this period<b>{money(claim.grossCents)}</b></div>
              <div>Retention 5%<b>{money(claim.retentionCents)}</b></div>
              <div>Amount due<b className="ok">{money(claim.dueCents)}</b></div>
              <div>Held back<b className="bad">{money(claim.heldCents)}</b></div>
            </div>
            <ul className="items">
              {claim.lines.map((l) => (
                <li key={l.line.id}>
                  <b>{l.line.id} {l.line.name}</b>
                  <br />
                  <small>
                    {l.thisQty} {l.line.unit} now at {money(l.line.rate)} = {money(l.thisCents)} · {l.toDateQty} of {l.line.scheduled} to date ({l.percent}%)
                  </small>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>

      <section id="holds" className={lit("holds")}>
        <h2>Held dockets</h2>
        {!built && <p className="mute">Build the claim to check the dockets.</p>}
        {built && holds.length === 0 && <p className="ok">Nothing is held. The claim is ready to send.</p>}
        {built && (
          <ul className="items">
            {holds.map((c) => (
              <li key={c.docket.id}>
                <b className="bad">{c.docket.id}</b> {c.heldCents > 0 && `${money(c.heldCents)} · `}
                {reason(c)}
                <div className="row">
                  {c.hold === "unsigned" && <button onClick={() => change(c.docket.id, { signedBy: "site rep (demo)" })}>Record signature for {c.docket.id}</button>}
                  {c.hold === "duplicate" && <button onClick={() => change(c.docket.id, { excluded: true })}>Remove double entry {c.docket.id}</button>}
                  {c.hold === "over-schedule" && <button onClick={() => variation(c)}>Approve variation for {c.docket.id}</button>}
                  {(c.hold === "no-line" || c.hold === "wrong-unit") && (
                    <select
                      aria-label={`Schedule line for ${c.docket.id}`}
                      value=""
                      onChange={(e) => change(c.docket.id, { lineId: e.target.value, unit: lineOf(e.target.value)!.unit })}
                    >
                      <option value="" disabled>Move to a line…</option>
                      {lines.filter((l) => c.hold === "no-line" ? l.unit === c.docket.unit : l.id !== c.docket.lineId).map((l) => (
                        <option key={l.id} value={l.id}>{l.name} ({l.unit})</option>
                      ))}
                    </select>
                  )}
                  {c.hold === "wrong-unit" && lineOf(c.docket.lineId) && (
                    <button onClick={() => change(c.docket.id, { unit: lineOf(c.docket.lineId)!.unit })}>
                      {c.docket.qty} was {lineOf(c.docket.lineId)!.unit}, correct the unit
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section id="pay" className={lit("pay")}>
        <h2>Pay sheet</h2>
        <p className="mute">Made-up agreement: weekdays 8 h ordinary, next 2 h at 1.5x, then 2x. Saturday 2 h at 1.5x then 2x. Sunday 2x.</p>
        <details>
          <summary>
            {pay.length} worker days, {money(pay.reduce((s, p) => s + p.cents, 0))} gross
            {built && `, ${pay.filter((p) => p.unbilled).length} paid but not yet billable`}
          </summary>
          <ul className="items">
            {pay.map((p) => (
              <li key={p.name + p.date}>
                <b>{p.name}</b> {day(p.date)}: {p.hours} h = {p.ordinary} ordinary, {p.x15} at 1.5x, {p.x2} at 2x = <b>{money(p.cents)}</b>
                {p.unbilled && <span className="bad"> · not yet billable</span>}
                {p.long && <span className="bad"> · over 12 h, check</span>}
              </li>
            ))}
          </ul>
        </details>
      </section>

      <section id="message" className={lit("message")}>
        <h2>Docket from a text message</h2>
        <textarea rows={3} aria-label="Foreman's message" value={text} onChange={(e) => { setText(e.target.value); setDraft(null); setNote(""); }} />
        <div className="row">
          <button onClick={() => { setDraft(readMessage(text, lines)); setNote(""); }}>Read message</button>
          <small>Read by fixed rules in this page, not by an AI model.</small>
        </div>
        {draft && (
          <div role="status">
            <p>
              Date {draft.date ? day(draft.date) : "?"} · crew {draft.crew ?? "?"} · {draft.qty ?? "?"} {draft.unit ?? ""} · line {lineOf(draft.lineId)?.name ?? "not sure"} · {draft.workers.length} workers · {draft.signedBy ? `signed ${draft.signedBy}` : "not signed"}
            </p>
            {draft.missing.length ? <p className="bad">Still needed: {draft.missing.join(", ")}.</p> : <button className="main" onClick={addDraft}>Add this docket</button>}
          </div>
        )}
        {note && <p className="ok" role="status">{note}</p>}
      </section>

      {step !== null && (
        <div className="tour" role="dialog" aria-label="Guided tour">
          <p>{step + 1} of {TOUR.length}. {TOUR[step].text}</p>
          <div className="row">
            <button disabled={step === 0} onClick={() => setStep(step - 1)}>Back</button>
            <button onClick={() => setStep(step === TOUR.length - 1 ? null : step + 1)}>{step === TOUR.length - 1 ? "Finish" : "Next"}</button>
            <button onClick={() => setStep(null)}>Close tour</button>
          </div>
        </div>
      )}
    </main>
  );
}
