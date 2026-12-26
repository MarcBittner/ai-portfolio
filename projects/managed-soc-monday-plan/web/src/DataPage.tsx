import { useState } from "react";
import { COLUMNS, LIMITS, readBook } from "./parse.ts";
import type { Fault, TextName, Texts } from "./parse.ts";
import { count } from "./plan.ts";

const TABLES: { name: TextName; title: string; help: string }[] = [
  { name: "alerts", title: "Alerts", help: "One Monday to Sunday week from your SIEM or ticket system. Times are Eastern unless they carry Z or an offset. minutes is analyst time from pick-up to close. Alerts of a client in parallel run belong here too." },
  { name: "clients", title: "Clients", help: "status is live or cutover. handling is any site or US only. The four _min columns are the contracted pick-up times in minutes." },
  { name: "roster", title: "Roster", help: "start is on the site's own clock. hourly_cost is the full cost of one analyst hour. Use one row for each group of days with the same heads." },
];

export function DataPage({ texts, onUse }: { texts: Texts; onUse: (t: Texts) => void }) {
  const [draft, setDraft] = useState(texts);
  const [table, setTable] = useState<TextName>("alerts");
  const [faults, setFaults] = useState<Fault[]>([]);
  const [fileFault, setFileFault] = useState("");
  const shown = TABLES.find((t) => t.name === table)!;
  const edit = (text: string) => {
    setDraft({ ...draft, [table]: text });
    setFaults([]);
    setFileFault("");
  };
  const load = async (file: File | undefined) => {
    if (!file) return;
    if (file.size > LIMITS.characters) return setFileFault("This file is too large. Load one week of alerts at a time.");
    const text = await file.text();
    if (text.includes("\0")) return setFileFault("This is not a text file. Save the sheet as CSV first.");
    edit(text);
  };
  return (
    <main className="data">
      <h1>Your data</h1>
      <p className="lead">
        Paste or load your own week, then press <b>Use this data</b>. The tables stay in this browser tab: the page has no permission to send
        data anywhere, and closing the tab removes them.
      </p>
      <div className="tabs" role="tablist">
        {TABLES.map((t) => (
          <button key={t.name} type="button" role="tab" aria-selected={t.name === table} onClick={() => setTable(t.name)}>
            {t.title}{faults.some((f) => f.table === t.name) ? " (check)" : ""}
          </button>
        ))}
      </div>
      <p>{shown.help}</p>
      <p className="quiet">
        Columns: {COLUMNS[table].need.join(", ")}{COLUMNS[table].may.length ? `. Optional: ${COLUMNS[table].may.join(", ")}` : ""}. Up to {LIMITS[table].toLocaleString("en-US")} rows.
      </p>
      <label className="file">
        Load a CSV file into {shown.title.toLowerCase()}
        <input key={table} type="file" accept=".csv,.tsv,.txt,text/csv" onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ""; }} />
      </label>
      {fileFault && <p className="wrong" role="alert">{fileFault}</p>}
      <textarea aria-label={`${shown.title} table`} spellCheck={false} wrap="off" value={draft[table]} onChange={(e) => edit(e.target.value)} />
      {faults.length > 0 && (
        <div className="outcome bad" role="alert">
          <p><b>{count(faults.length, "problem")} to correct. The plan still uses the earlier data.</b></p>
          <ul>
            {faults.slice(0, 8).map((f, i) => <li key={i}>{TABLES.find((t) => t.name === f.table)!.title}, line {f.line}: {f.text}</li>)}
            {faults.length > 8 && <li>And {faults.length - 8} more.</li>}
          </ul>
        </div>
      )}
      <div className="actions">
        <button
          type="button" className="primary"
          onClick={() => {
            const read = readBook(draft);
            setFaults(read.faults);
            if (read.book) onUse(draft);
            else setTable(read.faults[0].table);
          }}
        >
          Use this data
        </button>
        <a href="#plan">Back to the plan</a>
      </div>
    </main>
  );
}
