import { useState } from "react";
import type { Need, Plan, Pledge } from "./types";
import { money } from "./view";
import { show } from "./dates";
import { LIMITS } from "./check";

interface Found<T> { value: T; quote: string }
interface Reading {
  customer: Found<string> | null; date: Found<string> | null; worth: Found<number> | null; signed: Found<boolean>;
  needs: { piece: string; quote: string }[]; maybe: { piece: string; quote: string }[]; refused: string[];
  source: "model" | "rules"; label: string; why: string;
}

const newId = () => "p" + Math.random().toString(36).slice(2, 10);

export function NoteReader({ plan, note, setNote, add }: { plan: Plan; note: string; setNote: (n: string) => void; add: (p: Pledge) => boolean }) {
  const [reading, setReading] = useState<Reading | null>(null);
  const [turn, setTurn] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const read = async () => {
    setBusy(true); setError(""); setReading(null);
    try {
      const r = await fetch("/api/read-note", {
        method: "POST", headers: { "content-type": "application/json" }, signal: AbortSignal.timeout(45000),
        body: JSON.stringify({ note, from: plan.from, customers: plan.promises.map((p) => p.customer),
          pieces: plan.pieces.map(({ id, name, words }) => ({ id, name, words })) }),
      });
      if (!r.ok) throw new Error(String(r.status));
      setReading(await r.json());
      setTurn((t) => t + 1);
    } catch { setError("The note could not be read right now. Try again, or use \"Add a promise by hand\"."); } finally { setBusy(false); }
  };
  const name = (id: string) => plan.pieces.find((p) => p.id === id)?.name;
  const same = reading?.customer && plan.promises.find((p) => p.customer.toLowerCase() === reading.customer!.value.toLowerCase());

  return (
    <section className="reader">
      <h2>The founder just promised this</h2>
      <label><span className="hidden">Note from the call</span>
        <textarea rows={9} maxLength={4000} value={note} onChange={(e) => { setNote(e.target.value); setReading(null); }} /></label>
      <p className="soft">Change it, or write your own. The note goes to the server to be read, and to a language model if one is connected. This app does not store it.</p>
      <button className={reading ? "" : "main"} disabled={busy || !note.trim()} onClick={read}>{busy ? "Reading..." : "Read the note"}</button>
      {error && <p className="error" role="alert">{error}</p>}
      {reading && (
        <div className="reading">
          <p className="source"><span className="tag ok">{reading.source === "model" ? `Read by ${reading.label}` : "Read by plain rules"}</span> {reading.why}</p>
          <dl>
            <Line name="Customer" found={reading.customer} text={reading.customer?.value} />
            <Line name="Date" found={reading.date} text={reading.date && show(reading.date.value, true)} />
            <Line name="Worth" found={reading.worth} text={reading.worth && `${money(reading.worth.value)} a year`} />
            <Line name="Signed" found={reading.signed} text={reading.signed.value ? "Yes" : "No"} />
            {reading.needs.map((n) => <Line key={n.piece} name="Needs" found={n} text={name(n.piece)} />)}
            {!reading.needs.length && <Line name="Needs" found={null} />}
          </dl>
          {reading.refused.length > 0 && <div className="error"><strong>Refused, because the note does not back it:</strong><ul>{reading.refused.map((r, i) => <li key={i}>{r}</li>)}</ul></div>}
          {reading.maybe.length > 0 && <p>Also mentioned, tick if needed: {reading.maybe.map((m) => `${name(m.piece)} ("${m.quote}")`).join(", ")}.</p>}
          {same && <p className="error">{same.customer} already has a promise. This adds a second one. Use Edit below to change the first.</p>}
          <h3>Check it, then ask</h3>
          <PromiseForm key={turn} plan={plan} button="Can we keep it?" main
            start={{ id: newId(), customer: reading.customer?.value ?? "", date: reading.date?.value ?? "", worth: reading.worth?.value ?? 0,
              signed: reading.signed.value, needs: reading.needs.filter((n) => name(n.piece)).map((n) => ({ piece: n.piece })) }}
            save={(p) => { const ok = add(p); if (ok) setReading(null); return ok; }} />
        </div>
      )}
    </section>
  );
}

function Line({ name, found, text }: { name: string; found: { quote: string } | null; text?: string | null }) {
  return <div><dt>{name}</dt><dd>{found ? <>{text}{found.quote && <q>{found.quote}</q>}</> : <em>Not in the note. Fill it in below.</em>}</dd></div>;
}

export function PromiseForm({ plan, start, save, button, cancel, main }: {
  plan: Plan; start?: Pledge; save: (p: Pledge) => boolean; button: string; cancel?: () => void; main?: boolean;
}) {
  const [customer, setCustomer] = useState(start?.customer ?? "");
  const [date, setDate] = useState(start?.date ?? "");
  const [worth, setWorth] = useState(start ? String(start.worth) : "");
  const [signed, setSigned] = useState(start?.signed ?? false);
  const [needs, setNeeds] = useState<Need[]>(start?.needs ?? []);
  const [wrong, setWrong] = useState("");

  const submit = () => {
    const before = start && plan.promises.some((p) => p.id === start.id) ? start.date : "";
    const amount = Number(worth.replace(/[$,\s]/g, "") || "0");
    const full = plan.promises.length >= LIMITS.promises && !plan.promises.some((p) => p.id === start?.id);
    const problem = full ? `A plan takes at most ${LIMITS.promises} promises. Remove one first.` : !customer.trim() ? "Name the customer." : !date ? "Give the date that was promised."
      : date < plan.from && date !== before ? `That date is before the plan starts on ${show(plan.from, true)}.`
      : date > plan.until ? `That date is after ${show(plan.until, true)}, the end of the plan. First set "Shortcuts repaid by" to a later date.`
      : !Number.isFinite(amount) || amount < 0 ? "Worth a year must be a number."
        : !needs.length ? "Tick at least one thing they need." : "";
    setWrong(problem);
    if (problem) return;
    const kept = needs.map(({ by, ...n }) => (by && by > date ? { ...n, by } : n));
    if (!save({ id: start?.id ?? newId(), customer: customer.trim(), date, worth: amount, signed, needs: kept }))
      setWrong("The plan did not accept this. The reason is at the top of the page.");
  };
  const edit = (piece: string, more: Partial<Need> | null) => setNeeds((all) =>
    more === null ? all.filter((n) => n.piece !== piece)
      : all.some((n) => n.piece === piece) ? all.map((n) => (n.piece === piece ? { ...n, ...more } : n)) : [...all, { piece, ...more }]);

  return (
    <form className="promise" onSubmit={(e) => { e.preventDefault(); submit(); }}>
      <label className="field"><span>Customer</span><input value={customer} maxLength={80} onChange={(e) => setCustomer(e.target.value)} /></label>
      <label className="field"><span>Live by</span><input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label>
      <label className="field"><span>Worth a year ($)</span><input inputMode="numeric" value={worth} onChange={(e) => setWorth(e.target.value)} /></label>
      <label className="tick"><input type="checkbox" checked={signed} onChange={(e) => setSigned(e.target.checked)} /> Contract is signed</label>
      <fieldset>
        <legend>What they need</legend>
        {plan.pieces.map((p) => {
          const n = needs.find((x) => x.piece === p.id);
          return (
            <div key={p.id} className="need">
              <label className="tick"><input type="checkbox" checked={!!n} onChange={(e) => edit(p.id, e.target.checked ? {} : null)} /> {p.name}</label>
              {n && <label className="tick sub"><input type="checkbox" checked={!!n.strict} onChange={(e) => edit(p.id, { strict: e.target.checked || undefined })} /> proper way only</label>}
            </div>
          );
        })}
      </fieldset>
      {wrong && <p className="error" role="alert">{wrong}</p>}
      <div className="row">
        <button type="submit" className={main ? "main" : ""}>{button}</button>
        {cancel && <button type="button" onClick={cancel}>Cancel</button>}
      </div>
    </form>
  );
}
