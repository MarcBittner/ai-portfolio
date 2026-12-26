import { useEffect, useState } from "react";
import type { Desk, Line, View } from "./api";
import { Fields, Marked } from "./parts";
import { wordsOf } from "./view";

const rulingWords = { Goes: "Goes", Ask: "Ask first", Unclear: "Pick one", Held: "Stays here" };

export function Checked({ v, desk, busy, act }: { v: View; desk: Desk; busy: boolean; act: (what: string, path: string, body?: unknown) => void }) {
  const s = v.send;
  const open = s?.state === "Unknown" || s?.state === "Sending";
  const fixed = open || s?.state === "Delivered";
  const partner = desk.partners.find((p) => p.id === v.partnerId)!;
  const [note, setNote] = useState(v.note);
  useEffect(() => setNote(v.note), [v.note]);

  if (v.danger)
    return (
      <section className="card">
        <h3>What the checks let out</h3>
        <p className="body big">Nothing.</p>
        <p>{v.stopped ? "A person read danger in this message and stopped the handoff." : "The words marked on this page may mean danger."} {v.stopped ? "" : v.read.added > 0 ? "Word rules and the model read them." : "Word rules found them, and no model was given the message."}</p>
        <p>{v.phone === "Shared" ? "Others see this phone. Do not write or say why you are calling." : v.phone === "Stopped" ? "This number answered STOP, so do not text it." : "Check who has the phone before you say why you call."}</p>
        <p className="legend">The rules also stop on a false alarm. Nobody can switch the stop off here: a person handles the request by hand.</p>
        {v.events.length > 0 && <Log v={v} />}
      </section>
    );

  return (
    <section className="card">
      <h3>What the checks let out</h3>
      <p className="who">{v.read.by ? `Read by ${v.read.by} and by word rules.` : v.read.modelProblem ?? "Read by word rules. No model was asked."}
        {v.read.added > 0 && ` The model added ${v.read.added}.`}{v.read.refused.length > 0 && ` Dropped from its answer, ${v.read.refused.length}: ${v.read.refused.join(" ")}`}
        {v.read.by && v.read.modelProblem && ` ${v.read.modelProblem}`}</p>

      <label>Partner
        <select value={v.partnerId} disabled={busy || fixed} onChange={(e) => act("Changing", "partner", { partnerId: e.target.value })}>
          {desk.partners.map((p) => <option key={p.id} value={p.id}>{p.name}: {p.offers}</option>)}
        </select>
      </label>
      {v.noFit && !v.danger && <p className="legend ask-text">{v.noFit} {v.fits.length === 0 ? "No partner on the list fits. A person has to find help another way." : `Fits: ${v.fits.map((f) => desk.partners.find((p) => p.id === f)!.name).join(", ")}.`}</p>}

      <div className="paper">
        <p className="to">{fixed ? `Sent to ${s!.partnerName}${s!.removed.length > 0 ? ", without what was removed since" : ""}` : `${v.blockers.length ? "Would go" : "Goes"} to ${v.partnerName}`}</p>
        <Fields of={fixed ? s!.payload : v.payload} skip={fixed ? [] : ["note"]} />
        {!v.danger && !fixed && (
          <form onSubmit={(e) => { e.preventDefault(); act("Checking", "note", { note }); }}>
            <label>Note, written by {v.noteBy === "rules" ? "the rules" : v.noteBy === "model" ? "the model" : "you"}
              <textarea value={note} maxLength={1000} rows={3} onChange={(e) => setNote(e.target.value)} />
            </label>
            {note !== v.note && <button disabled={busy}>Check this note</button>}
            {v.noteBy === "you" && note === v.note && <button type="button" disabled={busy} onClick={() => act("Changing", "note", { note: "" })}>Use the written note again</button>}
            {v.noteFindings.length > 0 && <div className="faults" role="status"><Marked text={v.note} words={wordsOf(v.noteFindings, "note")} /><ul>{v.noteFindings.map((f, i) => <li key={i}><b>“{f.words}”</b> {f.why}</li>)}</ul></div>}
            {v.read.modelNoteHeld && <p className="legend ask-text">The model's note was held, the rules wrote this one. {v.read.modelNoteHeld}</p>}
          </form>
        )}
      </div>

      <div className={`bubble ${s?.textSent ? "" : "later"}`}>
        <p className="to">{s?.textSent ? `Text sent to ${v.phoneNumber} (simulated)` : "Text, only after the partner confirms"}</p>
        <p className="body">{(s?.state === "Delivered" ? s.textSent : v.text.body) ?? "No text."}</p>
        <p className="legend">{s?.state === "Delivered" ? s.textWhy : v.text.why}</p>
      </div>

      <h3>Why: one row per fact</h3>
      <p className="who">Tick only what {v.name} said yes to, for {v.partnerName}. {v.notCovered.length > 0 && `Not offered there, so not sent: ${v.notCovered.join(", ").toLowerCase()}.`}</p>
      <div className="scroll">
        <table>
          <thead><tr><th scope="col">Fact</th><th scope="col">Said yes</th><th scope="col">Partner</th><th scope="col">Result</th></tr></thead>
          <tbody>{[...v.lines].sort((a, b) => Number(a.ruling === "Goes") - Number(b.ruling === "Goes")).map((l) => <FactRow key={l.kind} l={l} label={desk.kinds[l.kind]} uses={l.required ? "Needs it" : partner.optional.includes(l.kind) ? "Can use it" : "Does not need it"}
            locked={busy || (fixed && !l.agreed)} act={act} />)}</tbody>
        </table>
      </div>

      {s && <Delivery v={v} />}
      <details>
        <summary>What the writing step sees</summary>
        <p className="legend">{desk.model ? "The model that writes the note is given this and nothing else." : "No model is connected. With one, the step that writes the note would be given this and nothing else."} The step that reads the message sees all of it, unless the word rules find danger first.</p>
        <pre>{JSON.stringify(v.shownToWriter, null, 1)}</pre>
      </details>
    </section>
  );
}

function FactRow({ l, label, uses, locked, act }: { l: Line; label: string; uses: string; locked: boolean; act: (what: string, path: string, body?: unknown) => void }) {
  return (
    <tr>
      <th scope="row">{label}<span>{l.shown}</span>
        {l.choices.map((c) => <button key={c} type="button" disabled={locked} onClick={() => act("Saving", "pick", { kind: l.kind, value: c })}>{c}</button>)}
        {l.options.length > 0 && l.required && <Answer l={l} label={label} locked={locked} save={(value) => act("Saving", "answer", { kind: l.kind, value })} />}</th>
      <td><label className="tick"><input type="checkbox" checked={l.agreed} disabled={locked || l.kind === "Safety"} onChange={(e) => act("Saving", "agreed", { kind: l.kind, on: e.target.checked })} /><span className="sr">{label}: said yes</span></label></td>
      <td>{uses}</td>
      <td><b className={`tag ${l.ruling.toLowerCase()}`}>{rulingWords[l.ruling]}</b><span>{l.why}</span></td>
    </tr>
  );
}

function Answer({ l, label, locked, save }: { l: Line; label: string; locked: boolean; save: (value: string) => void }) {
  const [ages, setAges] = useState("");
  if (l.kind !== "Children")
    return (
      <select aria-label={`${label}: their answer`} value="" disabled={locked} onChange={(e) => e.target.value && save(e.target.value)}>
        <option value="">Write down their answer</option>
        {l.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    );
  return (
    <form onSubmit={(e) => { e.preventDefault(); save(ages); }}>
      <label>{l.options[0].label}<input value={ages} onChange={(e) => setAges(e.target.value)} disabled={locked} maxLength={40} required /></label>
      <button disabled={locked}>Write down</button>
    </form>
  );
}

function Delivery({ v }: { v: View }) {
  const s = v.send!;
  const [, tick] = useState(0);
  useEffect(() => { const t = setInterval(() => tick((n) => n + 1), 1000); return () => clearInterval(t); }, []);
  const left = s.nextCheck ? Math.max(0, Math.ceil((Date.parse(s.nextCheck) - Date.now()) / 1000)) : 0;
  return (
    <div className="delivery">
      <h3>Did it arrive?</h3>
      {s.state === "Unknown" && <p className="who">If you do nothing, the app asks the partner by itself {left > 0 ? `in ${left} seconds` : "now"}.</p>}
      <Log v={v} />
      <details open={s.state === "Delivered"}>
        <summary>What the partner's system holds under {s.key}</summary>
        {s.state === "Unknown" || s.state === "Sending" ? <p className="legend">You find out when you ask.</p> : s.copy ? <><p className="legend">One copy, read from the partner's own database.</p><Fields of={s.copy} /></> : <p className="legend">Nothing.</p>}
      </details>
    </div>
  );
}

const Log = ({ v }: { v: View }) => <ol className="log">{v.events.map((e, i) => <li key={i}><time dateTime={e.at}>{new Date(e.at).toLocaleTimeString()}</time> {e.text}</li>)}</ol>;
