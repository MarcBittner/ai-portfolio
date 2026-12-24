import { useState, type Dispatch, type SetStateAction } from "react";
import { ApiError, call } from "./api";
import { fromForm, needsHand, readingToForm, slug, withPilot, type Form } from "./logic";
import { PilotForm } from "./PilotForm";
import type { Desk, Reading, Review, Sample } from "./types";
import { Badge } from "./ui";

export interface Draft { text: string; form: Form; reading: Reading | null; id: string | null; filled?: string[] }

export const firstDraft = (s: Sample): Draft =>
  ({ text: s.note.note, form: { ...s.note.about, takes_from: s.note.about.takes_from ?? "" }, reading: null, id: null });

const show = (v: number | string) => (typeof v === "number" ? v.toLocaleString("en-US") : v === "random" ? "random group" : "earlier period");

interface Props {
  sample: Sample; desk: Desk; review: Review; draft: Draft; setDraft: Dispatch<SetStateAction<Draft | null>>; busy: boolean;
  commit: (d: Desk, what: string) => Promise<string | null>;
}

export function Claim({ sample, desk, review, draft, setDraft, busy, commit }: Props) {
  const [reading, setReading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  // Held here and not worked out while typing, or the form would fold under the first letter.
  const [open, setOpen] = useState(() => needsHand(draft.form));
  const r = draft.reading;
  const row = review.pilots.find((p) => p.id === draft.id);
  const isSample = draft.text.includes(sample.note.note.split("\n")[0]);
  const hasReply = draft.text.includes(sample.note.reply);

  async function read() {
    setReading(true); setError(null); setCopied(false);
    try {
      const got = await call<Reading>("/api/read-note", { text: draft.text });
      const own = !isSample && draft.form.name === sample.note.about.name;
      const form = readingToForm(got, own ? {} : draft.form, draft.filled);
      setOpen(needsHand(form));
      // The text may have changed while the note was read; then this reading is about other words.
      setDraft((d) => (d?.text !== draft.text ? d
        : { ...d, reading: got, form, filled: Object.keys(got.fields), id: own ? null : d.id }));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The note could not be read.");
    } finally { setReading(false); }
  }

  async function add() {
    try {
      const known = draft.id && desk.pilots.some((p) => p.id === draft.id) ? draft.id : null;
      const id = known ?? slug(draft.form.name ?? "", desk.pilots.map((p) => p.id));
      const links = desk.pilots.some((p) => p.id === draft.form.takes_from) ? draft.form : { ...draft.form, takes_from: "" };
      const p = fromForm(links, id);
      const problem = await commit(withPilot(desk, p), known ? `${p.name} has new numbers` : `${p.name} added`);
      setError(problem);
      if (!problem) setDraft((d) => d && { ...d, id });
    } catch (e) { setError((e as Error).message); setOpen(true); }
  }

  const questions = r ? r.missing.map((m, i) => `${i + 1}. ${m.question}`).join("\n") : "";
  const label = r?.source === "model" ? "Read by a language model. Code checked each number against the note."
    : r?.model_problem ? `The language model ${r.model_problem}. Fixed rules read the note instead.`
      : "Read by fixed rules. No language model is connected.";
  return (
    <>
      <p><a href="#/">← Back to the quarter</a></p>
      <h1>A new claim from a team</h1>
      <p className="lead">Paste what the pilot's owner wrote. The desk copies the numbers out, says what is missing, and decides.
        {sample.model && " The text of the note goes to a language model."}</p>
      <section className="card">
        <label className="wide"><span>The owner's note</span>
          <textarea rows={9} maxLength={6000} value={draft.text}
            onChange={(e) => setDraft({ ...draft, text: e.target.value, reading: null })} /></label>
        <div className="buttons">
          <button className="primary" disabled={reading || !draft.text.trim()} onClick={read}>{reading ? "Reading…" : "Read the note"}</button>
          {isSample && !hasReply && row && <button className="next"
            onClick={() => setDraft({ ...draft, text: `${draft.text.trimEnd()}\n\n${sample.note.reply}`, reading: null })}>Load the owner's reply</button>}
          <button onClick={() => { setDraft({ text: "", form: {}, reading: null, id: null }); setError(null); }}>Clear for my own note</button>
          {!isSample && <button onClick={() => { setDraft(firstDraft(sample)); setError(null); }}>Bring back the sample note</button>}
        </div>
        {hasReply && !r && <p className="muted">The reply is at the end of the note. Press Read the note again.</p>}
      </section>
      {r && <section className="card">
        <h2>What the note says</h2>
        <p className={`source ${r.source}`}>{label}</p>
        {Object.keys(r.fields).length === 0 ? <p>No number in this note could be used. Fill in the form below by hand.</p> :
          <div className="scroll"><table className="words">
            <thead><tr><th>Number</th><th className="r">Value</th><th>The words it comes from</th></tr></thead>
            <tbody>{Object.entries(r.fields).map(([k, f]) => (
              <tr key={k}><td>{f.label}</td><td className="r"><b>{show(f.value)}</b></td>
                <td><q>{f.quote}</q>{r.source === "model" && f.by === "rules" && <em> Found by the rules, not by the model.</em>}
                  {f.other !== undefined && <em> The rules read {show(f.other)} here. Please check.</em>}</td></tr>
            ))}</tbody>
          </table></div>}
        {r.refused.length > 0 && <div className="note"><b>Refused from the model:</b>
          <ul>{r.refused.map((x) => <li key={x.field}>{x.field.replace(/_/g, " ")} = {x.value}: {x.why}</li>)}</ul></div>}
        {r.missing.length > 0 && <div className="note warn"><b>Ask the owner:</b>
          <ol>{r.missing.map((m) => <li key={m.field}>{m.question}</li>)}</ol>
          <button onClick={() => navigator.clipboard?.writeText(questions).then(() => setCopied(true), () => setCopied(false))}>
            {copied ? "Copied" : "Copy the questions"}</button></div>}
        <details open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
          <summary>Check or correct the numbers</summary>
          <PilotForm form={draft.form} set={(form) => setDraft({ ...draft, form })} others={desk.pilots.filter((p) => p.id !== draft.id)} />
        </details>
        <div className="buttons"><button className="primary" disabled={busy} onClick={add}>{row ? "Update the review" : "Add to the review"}</button></div>
      </section>}
      {error && <p className="error" role="alert">{error}</p>}
      {row && <section className="card verdict" aria-live="polite">
        <h2>{desk.pilots.find((p) => p.id === row.id)?.name} <Badge decision={row.decision} /></h2>
        <p>{row.why}</p>
        <p><b>Next:</b> {row.next_step}</p>
        <p><a href="#/">See the quarter's plan</a> · <a href={`#/pilot/${row.id}`}>See how it was counted</a></p>
      </section>}
    </>
  );
}
