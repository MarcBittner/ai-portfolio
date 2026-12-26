import { useState } from "react";
import { unwatched } from "./engine";
import { FileView } from "./FileView";
import { FACTS, FACT_NAME, show } from "./guidelines";
import { NO_WORK, type Own, type State } from "./state";
import type { FactId, Limits, Reading, Rule, Submission } from "./types";
import { SWITCH, list } from "./words";

const day = (back: number) => new Date(Date.now() - back * 86_400_000).toISOString().slice(0, 10);

export const sample = () => `Application, ${day(8)}
Operations: storage of packaged garden furniture
Roof: 14 years old
Building is fully sprinklered

Schedule of values, ${day(10)}
Total insured value: $19,500,000

Broker email, ${day(6)}
With the second building the values now total $27.5 million.

Inspection report, ${day(40)}
Roof is 17 years old by the permit.

Loss run, ${day(25)}
Total incurred, last five years: $42,300

Hazard lookup
35 miles from the coast
`;

interface Props {
  state: State;
  rule: Rule;
  limits: Limits;
  update: (change: Partial<State>) => void;
  work: State["work"][string];
  setRule: (change: Partial<Rule>) => void;
  setWork: (w: State["work"][string]) => void;
}

export function OwnPage({ state, rule, limits, update, work, setWork, setRule }: Props) {
  const own = state.own;
  const missed = own ? unwatched(own.submission, rule) : [];
  const [text, setText] = useState(own?.text ?? sample);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function read() {
    setBusy(true);
    setError("");
    try {
      const r = await fetch("api/read", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ text }), signal: AbortSignal.timeout(35_000) });
      const d = await r.json().catch(() => null);
      if (!r.ok || !d) throw new Error(typeof d?.detail === "string" ? d.detail : "The server could not read this. Try again.");
      const readings: Reading[] = d.readings.map((x: Reading) => ({ fact: x.fact, value: x.value, doc: x.doc, quote: x.quote, conf: null }));
      const submission: Submission = { id: "own", insured: "Your submission", place: "", asOf: day(0), docs: d.docs, readings };
      const next: Own = { text, submission, reader: d.reader, by: d.readings.map((x: { by: string }) => x.by), dropped: d.dropped };
      update({ own: next, work: { ...state.work, own: NO_WORK } });
      setTimeout(() => document.getElementById("read")?.scrollIntoView({ block: "start" }), 50);
    } catch (e) {
      const said = e instanceof Error ? e.message : "";
      setError(e instanceof TypeError || (e instanceof DOMException) ? "The server did not answer. Your text is still here. Try again." : said);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <h1>Try the rule on a submission of your own</h1>
      <p className="lede">Paste or edit the text. Start each document with its name on a line of its own, and a date if it has one. Your rule then decides whether to stop and ask. The text is read once and not kept on the server.</p>
      <form className="paste" onSubmit={(e) => { e.preventDefault(); void read(); }}>
        <label htmlFor="text">Submission text</label>
        <textarea id="text" value={text} rows={16} spellCheck={false} onChange={(e) => setText(e.target.value)} />
        <p className="hint">Names it knows: Application, Broker email, Schedule of values, Renewal form, Loss run, Website, Inspection report, Appraisal, Hazard lookup, Expiring policy file.</p>
        <p className="row">
          <button className="main" disabled={busy}>{busy ? "Reading" : "Read this submission"}</button>
          <button type="button" onClick={() => setText(sample())}>Put the sample back</button>
        </p>
        {error && <p className="bad" role="alert">{error}{own && " Below is still the last text that was read."}</p>}
      </form>
      {own && (
        <>
          <ReadBy own={own} />
          {missed.length > 0 && (
            <div className="unwatched">
              <p><b>Your rule misses something here.</b> Two sources disagree on {list(missed.map((f) => FACT_NAME[f].toLowerCase()))}, and your rule does not watch for that.</p>
              <button onClick={() => setRule({ disagree: true })}>Turn on: {SWITCH.disagree}</button>
            </div>
          )}
          <FileView s={own.submission} rule={rule} limits={limits} work={work} setWork={setWork} />
        </>
      )}
    </main>
  );
}

function ReadBy({ own }: { own: Own }) {
  const { reader, submission, dropped, by } = own;
  const missing = FACTS.filter((f) => !submission.readings.some((r) => r.fact === f));
  return (
    <section className="readby" id="read">
      <h2>{reader.kind === "model" ? `Read by a model (${reader.label}) and by word rules` : "Read by word rules, not by a model"}</h2>
      <p>
        {reader.kind === "model" ? "Code kept a model reading only when its quote is in your text and the quote contains the number. Code does not check the model's business class, its yes or no on sprinklers, or whether it gave a number to the right fact." : reader.note}
        {" "}Pasted text gets no confidence score, so the switch "The agent is unsure of its reading" has no effect here.
      </p>
      <ul className="reads">
        {submission.readings.map((r, i) => (
          <li key={i}><b>{FACT_NAME[r.fact as FactId]}: {show(r.fact, r.value)}</b> <span className="soft">{submission.docs[r.doc].title}, found by {by[i].replace("rules", "word rules")}</span></li>
        ))}
      </ul>
      {missing.length > 0 && <p>Not found: {list(missing.map((f) => FACT_NAME[f].toLowerCase()))}.</p>}
      {dropped.length > 0 && (
        <details>
          <summary>{dropped.length} model {dropped.length === 1 ? "reading" : "readings"} thrown out</summary>
          <ul>{dropped.map((d, i) => <li key={i}>{d.fact} = {d.value}: {d.why} <q>{d.quote}</q></li>)}</ul>
        </details>
      )}
    </section>
  );
}
