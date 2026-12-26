import { useState } from "react";
import type { Offer } from "./data";
import { USE_LABEL, usd, type Lot, type Terms, type Use } from "./engine";
import { Scroll } from "./parts";

const SAMPLE = `Bluefin Research would like to license Quantum Materials Record and Lattice and Field Letters.
We will use the articles for retrieval-augmented generation in our assistant for engineers. We also want to train our foundation models and any successor models.
We offer a total fee of $1.4 million for a term of three years. The license is non-exclusive.
We will store a full copy in our cloud. We cannot offer audit rights.
Each answer cites the article and links to it.
Please reply within 8 weeks.`;

interface Read { value: unknown; quote: string }
interface Answer {
  fields: Record<string, Read>;
  suggested: Record<string, Read>;
  rejected: string[];
  flags: string[];
  source: "rules" | "model";
  note: string;
}

const LABEL: [string, string][] = [
  ["buyer", "Buyer"], ["uses", "Uses asked for"], ["blocks", "Blocks of articles"], ["fee", "Total fee"], ["years", "Term in years"], ["deadline_weeks", "Deadline in weeks"],
  ["exclusive", "Exclusive license"], ["any_model", "Training covers any later model"], ["keep_copy", "Keeps the articles after the term"], ["bulk", "Full copy delivered"],
  ["figures", "Figures as well as text"], ["commercial", "Commercial buyer"], ["audit", "Right to audit"], ["named_hosts", "Outside hosts are named"],
  ["usage_reports", "Usage reports"], ["corrections", "Retraction feed is applied"], ["credit", "Answers credit and link the article"],
];

export function toOffer(f: Record<string, Read>, id: string): Offer {
  const is = (k: string) => f[k].value === true;
  const uses = f.uses.value as Use[];
  const asked: Terms = {
    scope: Object.fromEntries((f.blocks.value as string[]).map((b) => [b, [...uses]])), clear: [],
    fee: Number(f.fee.value), years: Number(f.years.value), commercial: is("commercial"), exclusive: is("exclusive"), anyModel: is("any_model"),
    keepCopy: is("keep_copy"), bulk: is("bulk"), audit: is("audit"), namedHosts: is("named_hosts"), usageReports: is("usage_reports"),
    corrections: is("corrections"), credit: is("credit"), figures: is("figures"),
  };
  return { id, buyer: String(f.buyer.value).trim() || "Unnamed buyer", kind: "From a letter", deadlineWeeks: Number(f.deadline_weeks.value), asked };
}

export function ReaderPage({ lots, add }: { lots: Lot[]; add: (o: Offer) => void }) {
  const [text, setText] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [id, setId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const names = new Map(lots.map((l) => [l.id, `${l.collection}, ${l.years}`]));
  const show = (key: string, v: unknown): string => {
    if (key === "uses") return (v as Use[]).map((u) => USE_LABEL[u]).join(", ");
    if (key === "blocks") return (v as string[]).length === lots.length ? "All blocks in your ledger" : (v as string[]).map((b) => names.get(b)).join("; ");
    if (key === "fee") return v ? usd(v as number) : "None stated";
    return typeof v === "boolean" ? (v ? "Yes" : "No") : String(v);
  };
  const send = async () => {
    setError("");
    setAnswer(null);
    if (!text.trim()) { setError("Paste the letter first, or press Use the sample letter."); return; }
    setBusy(true);
    try {
      const res = await fetch("/api/read-offer", {
        method: "POST", headers: { "content-type": "application/json" }, signal: AbortSignal.timeout(45_000),
        body: JSON.stringify({ text, blocks: lots.map(({ id, collection, years }) => ({ id, collection, years })) }),
      });
      const body = await res.json();
      if (res.ok) { setAnswer(body as Answer); setId(`letter-${Date.now()}`); }
      else setError(typeof body.detail === "string" ? body.detail : "The letter could not be read.");
    } catch {
      setError("The server did not answer. Your letter is still here. Try again in a moment.");
    } finally {
      setBusy(false);
    }
  };
  const rename = (value: string) => setAnswer((a) => a && { ...a, fields: { ...a.fields, buyer: { ...a.fields.buyer, value } } });
  const accept = (key: string) => {
    if (!answer) return;
    const { [key]: taken, ...rest } = answer.suggested;
    setAnswer({ ...answer, fields: { ...answer.fields, [key]: taken }, suggested: rest });
  };
  return (
    <>
      <section>
        <h2>Turn an offer letter into terms</h2>
        <p>Paste the letter or email. What it does not say is read against you, because the buyer will read it that way later.</p>
        <textarea aria-label="Offer letter" rows={10} maxLength={20_000} value={text} onChange={(e) => setText(e.target.value)} placeholder="Paste the buyer's letter here" />
        <div className="row">
          <button onClick={() => setText(SAMPLE)}>Use the sample letter</button>
          <button className="primary" disabled={busy} onClick={send}>{busy ? "Reading..." : "Read the letter"}</button>
        </div>
        <p className="hint">The letter goes to this desk's server to be read, and to a language model if one is connected. It is not stored.</p>
        {error && <p role="alert" className="error">{error}</p>}
      </section>
      {answer && (
        <section>
          <h3>What the letter asks for</h3>
          <p className="source"><b>{answer.source === "model" ? "Rules and model" : "Rules only, no model"}.</b> {answer.note}</p>
          {answer.flags.map((f) => <p key={f} className="error">{f}</p>)}
          {Object.entries(answer.suggested).map(([key, s]) => (
            <div key={key} className="why"><p>The model reads <b>{LABEL.find(([k]) => k === key)?.[1]}: {show(key, s.value)}</b> in “{s.quote}”. The rules could not confirm it, so you decide.</p>
              <button onClick={() => accept(key)}>Accept this reading</button></div>))}
          <div className="row"><button className="primary" onClick={() => add(toOffer(answer.fields, id))}>Add to offers</button></div>
          <p className="hint">Check each line first. If a use or a journal is wrong, change the letter above and read it again. Fee, term and clauses can be corrected after you add the offer.</p>
          <Scroll><table className="reading cards">
            <thead><tr><th>Term</th><th>Reading</th><th>Sentence in the letter</th></tr></thead>
            <tbody>{LABEL.map(([key, label]) => {
              const f = answer.fields[key];
              return <tr key={key}><th scope="row">{label}</th><td data-label="Reading">{key === "buyer" ? <input aria-label="Buyer" maxLength={60} value={String(f.value)} onChange={(e) => rename(e.target.value)} /> : show(key, f.value)}</td><td data-label="Sentence in the letter">{f.quote ? `“${f.quote}”` : <span className="silent">{key === "exclusive" ? "Not stated, so not asked for" : key === "buyer" ? "Not found. Type the name here." : key === "fee" ? "Not found. Enter it after you press Add to offers." : key === "deadline_weeks" ? "Not stated. Set to 8 to start with." : key === "years" ? "Not stated. Set to 5." : "Not stated, so read against you"}</span>}</td></tr>;
            })}</tbody>
          </table></Scroll>
          {answer.rejected.length > 0 && <><h3>What the model got wrong</h3><ul>{answer.rejected.map((x) => <li key={x}>{x}</li>)}</ul></>}
        </section>
      )}
    </>
  );
}
