import { useState } from "react";
import { getPlan, Refused } from "./api.ts";
import type { Answer, Desk, Fault, Sample, Table } from "./types.ts";
import { count, sameTables } from "./words.ts";

const ABOUT: [Table, string, string][] = [
  ["changes", "Changes that wait for approval", "agent is pass or flag. minutes is the time of a full review. blocks_release is yes when a release cannot freeze without the change."],
  ["people", "Reviewers", "Put a semicolon between areas. hours is what each one has for reviews this week."],
  ["areas", "Areas", "repair_days is what one defect costs after release. With always_a_person on yes, the agent's word is never enough."],
  ["reviews", "Past reviews", "person is approve, send back or none. defect is yes when the change had a real one, whoever found it. Changes that shipped less than 28 days ago do not count yet."],
  ["tests", "Known-bug tests of your agent", "Your own test results, one line for each version and area. A new version starts without a record."],
];
const BIGGEST = 300_000;

export function DataPage({ draft, current, sample, onDraft, onUse }: { draft: Desk; current: Desk; sample: Sample; onDraft: (d: Desk) => void; onUse: (d: Desk, a: Answer) => void }) {
  const [faults, setFaults] = useState<Fault[]>([]);
  const [wrong, setWrong] = useState("");
  const [busy, setBusy] = useState(false);

  const use = async () => {
    if (busy) return;
    setBusy(true);
    setWrong("");
    setFaults([]);
    const own = !sameTables(draft.tables, sample.tables);
    const version = draft.version.trim();
    // Nothing new in the tables: keep the hours and the test run that belong to them.
    const same = version === current.version && sameTables(draft.tables, current.tables);
    const next: Desk = same ? { ...current, today: draft.today } : { ...draft, version, hours: {}, own, run: null };
    try {
      onUse(next, await getPlan(next));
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
    onDraft({ ...draft, tables: { ...draft.tables, [table]: text } });
  };
  const title = (t: Table) => ABOUT.find((x) => x[0] === t)![1];

  return (
    <main>
      <section className="brief">
        <h1>Put your own week in</h1>
        <p className="lead">Five tables, as CSV or pasted from a spreadsheet. The server plans with them and does not keep them.</p>
      </section>
      <section className="use">
        <label>Today <input type="date" value={draft.today} onChange={(e) => onDraft({ ...draft, today: e.target.value })} /></label>
        <label>Agent version in use <input size={8} maxLength={40} value={draft.version} onChange={(e) => onDraft({ ...draft, version: e.target.value })} /></label>
        <button className="main" disabled={busy || !draft.today || !draft.version.trim()} onClick={use}>{busy ? "Reading..." : "Use this data"}</button>
        <button onClick={() => { onDraft({ ...draft, tables: sample.tables, today: sample.today, version: sample.version }); setFaults([]); setWrong(""); }}>Put the sample back</button>
        <div role="status">
          {wrong && <p className="bad">{wrong}</p>}
          {faults.length > 0 && (
            <ul className="bad">
              {faults.slice(0, 8).map((f, i) => <li key={i}><b>{title(f.table)}, line {f.line}:</b> {f.text}</li>)}
              {faults.length > 8 && <li>and {count(faults.length - 8, "more line")}</li>}
            </ul>
          )}
        </div>
      </section>
      {ABOUT.map(([t, name, text]) => (
        <section key={t}>
          <h2>{name}</h2>
          <p className="text">{text}</p>
          <p className="fine">Columns: {sample.columns[t].join(", ")}</p>
          <textarea className="csv" rows={Math.min(12, draft.tables[t].split("\n").length + 1)} spellCheck={false} wrap="off" aria-label={name}
            value={draft.tables[t]} onChange={(e) => onDraft({ ...draft, tables: { ...draft.tables, [t]: e.target.value } })} />
          <label className="file">Load a CSV file <input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={(e) => {
            void load(t, e.target.files?.[0]);
            e.target.value = "";
          }} /></label>
        </section>
      ))}
    </main>
  );
}
