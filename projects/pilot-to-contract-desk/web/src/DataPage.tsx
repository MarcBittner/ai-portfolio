import { useEffect, useState } from "react";
import { getAnswer, Refused } from "./api.ts";
import type { Answer, Desk, Fault, Sample, Table } from "./types.ts";

const ABOUT: [Table, string, string][] = [
  ["kinds", "The client's volumes", "One line for each kind of case. minutes_by_hand is what a person needs today. cost_of_a_mistake is what one wrong case costs the client."],
  ["log", "The pilot log", "One line for each case and design. confidence is from 0 to 1, as the design gave it. right is yes or no, as a person judged it. Cases are split in the order they stand here."],
];
const BIGGEST = 500_000;

/** Keeps what is typed, so the field can be empty for a moment. An empty field is refused by name when it is used. */
function Amount({ value, onValue, ...rest }: { value: number; onValue: (n: number) => void; min: number; max?: number }) {
  const [typed, setTyped] = useState(String(value));
  const read = (s: string) => (s === "" ? NaN : Number(s));
  useEffect(() => setTyped((s) => (Object.is(read(s), value) ? s : Number.isNaN(value) ? "" : String(value))), [value]);
  return <input type="number" step="any" {...rest} value={typed} onChange={(e) => { setTyped(e.target.value); onValue(read(e.target.value)); }} />;
}

export function DataPage({ draft, sample, onDraft, onUse }: { draft: Desk; sample: Sample; onDraft: (d: Desk) => void; onUse: (d: Desk, a: Answer) => void }) {
  const [faults, setFaults] = useState<Fault[]>([]);
  const [wrong, setWrong] = useState("");
  const [busy, setBusy] = useState(false);
  const change = (part: Partial<Desk>) => onDraft({ ...draft, ...part });

  const use = async () => {
    if (busy) return;
    setBusy(true);
    setWrong("");
    setFaults([]);
    const own = draft.tables.kinds !== sample.tables.kinds || draft.tables.log !== sample.tables.log || draft.client.trim() !== sample.client;
    const next: Desk = { ...draft, client: draft.client.trim(), draft_design: draft.draft_design.trim(), forced: [], promise: draft.bar, plan: null, stage: "draft", own };
    try {
      onUse(next, await getAnswer(next));
    } catch (e) {
      setWrong(e instanceof Refused ? e.message : "That did not work. Try again.");
      if (e instanceof Refused) setFaults(e.faults);
      setBusy(false);
    }
  };
  const load = async (table: Table, file: File | undefined) => {
    if (!file) return;
    if (file.size > BIGGEST) return setWrong(`${file.name} is too large. A table may have ${BIGGEST / 1000} KB.`);
    const text = await file.text();
    if (text.includes("\0") || text.includes("\uFFFD")) return setWrong(`${file.name} is not a text file. Save the sheet as CSV first.`);
    setWrong("");
    change({ tables: { ...draft.tables, [table]: text } });
  };
  const back = () => {
    const { tables, client, bar, person_hour, credit, draft_design } = sample;
    change({ tables, client, bar, person_hour, credit, draft_design });
    setFaults([]);
    setWrong("");
  };

  return (
    <main>
      <section className="brief">
        <h1>Put your own pilot in</h1>
        <p className="lead">Two tables, as CSV or pasted from a spreadsheet. The server reads them for each answer and does not keep them.</p>
      </section>
      <section className="use">
        <label>Client <input maxLength={60} value={draft.client} onChange={(e) => change({ client: e.target.value })} /></label>
        <label>Design in the draft <input maxLength={60} value={draft.draft_design} onChange={(e) => change({ draft_design: e.target.value })} /></label>
        <label>Promised right, % <Amount min={50} max={99} value={Math.round(draft.bar * 100)} onValue={(n) => change({ bar: Math.round(n) / 100 })} /></label>
        <label>Cost of a person's hour, $ <Amount min={0} value={draft.person_hour} onValue={(n) => change({ person_hour: n })} /></label>
        <label>Credit for a missed month, $ <Amount min={0} value={draft.credit} onValue={(n) => change({ credit: n })} /></label>
        <div className="actions">
          <button className="main" disabled={busy || !draft.client.trim() || !draft.draft_design.trim()} onClick={use}>{busy ? "Reading..." : "Use this pilot"}</button>
          <button onClick={back}>Put the sample back</button>
        </div>
        <div role="status">
          {wrong && <p className="bad">{wrong}</p>}
          {faults.length > 0 && (
            <ul className="bad">
              {faults.slice(0, 8).map((f, i) => <li key={i}><b>{ABOUT.find((x) => x[0] === f.table)![1]}, line {f.line}:</b> {f.text}</li>)}
              {faults.length > 8 && <li>and more lines after these</li>}
            </ul>
          )}
        </div>
      </section>
      {ABOUT.map(([t, name, text]) => (
        <section key={t}>
          <h2>{name}</h2>
          <p className="text">{text}</p>
          <p className="fine">Columns: {sample.columns[t].join(", ")}</p>
          <textarea className="csv" rows={Math.min(14, draft.tables[t].split("\n").length + 1)} spellCheck={false} wrap="off" aria-label={name}
            value={draft.tables[t]} onChange={(e) => change({ tables: { ...draft.tables, [t]: e.target.value } })} />
          <label className="file">Load a CSV file <input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={(e) => {
            void load(t, e.target.files?.[0]);
            e.target.value = "";
          }} /></label>
        </section>
      ))}
    </main>
  );
}
