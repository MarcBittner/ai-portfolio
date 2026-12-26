import { useState } from "react";
import type { Fault, TableName, Tables } from "./csv";

const TABLES: Record<TableName, { tab: string; help: string }> = {
  work: { tab: "Work asked for", help: "One line per request, at most 14. evidence is estimate, finance or pilot. quarters is 1 or 2. due_by_quarter is 1 or 2 when the date cannot move. Requests with the same option_of are designs for one problem, so at most one is chosen. needs names another request or an option group. Then one column of weeks per team." },
  teams: { tab: "Teams", help: "One line per team, at most 8. keep_running_weeks is patching, support and on-call in one quarter, without incidents." },
  incidents: { tab: "Incidents", help: "One line per team that worked on an incident. Repeat the incident number for a second team. showed_in is where people noticed it, cause is what the review found." },
  pilots: { tab: "AI pilots", help: "One line per request whose evidence is pilot. Cases handled without and with the tool, their average minutes, the standard deviation, and how many had a mistake." },
};

export function YourData(p: {
  tables: Tables; faults: Fault[]; edited: boolean; table: TableName; setTable: (t: TableName) => void;
  edit: (t: Tables) => void; discard: () => void; use: (t: Tables) => boolean;
}) {
  const [said, setSaid] = useState("");
  const file = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > 1_000_000) return setSaid("That file is over 1 MB. Export only the columns named below.");
    setSaid(`${f.name} is loaded into "${TABLES[p.table].tab}". Press Check and use this data.`);
    p.edit({ ...p.tables, [p.table]: await f.text() });
  };
  return (
    <section>
      <h2>Use your own numbers</h2>
      <p>Four tables, as comma-separated text. Paste from a spreadsheet, load a file or edit in place. Nothing leaves this browser.</p>
      <div className="tabs small-tabs">
        {(Object.keys(TABLES) as TableName[]).map((k) => (
          <button key={k} aria-pressed={p.table === k} onClick={() => p.setTable(k)}>{TABLES[k].tab}{p.faults.some((f) => f.table === k) && " (!)"}</button>
        ))}
      </div>
      <p className="small">{TABLES[p.table].help}</p>
      {p.faults.length > 0 && <div className="broken" role="alert">
        <b>Not used yet. {p.faults.length === 1 ? "One line needs" : `${p.faults.length} things need`} a correction:</b>
        <ul>{p.faults.slice(0, 12).map((f, i) => <li key={i}><button className="link" onClick={() => p.setTable(f.table)}>{TABLES[f.table].tab}, line {f.line}</button>: {f.text}</li>)}</ul>
        {p.faults.length > 12 && <p>And {p.faults.length - 12} more.</p>}
      </div>}
      <textarea className="csv" spellCheck={false} wrap="off" rows={18} aria-label={TABLES[p.table].tab} value={p.tables[p.table]}
        onChange={(e) => { setSaid(""); p.edit({ ...p.tables, [p.table]: e.target.value }); }} />
      <div className="buttons">
        <button onClick={() => { setSaid(""); p.use(p.tables); }}>Check and use this data</button>
        <label className="file">Load a CSV file<input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={(e) => { void file(e.target.files?.[0]); e.target.value = ""; }} /></label>
        {p.edited && <button className="quiet" onClick={() => { setSaid(""); p.discard(); }}>Discard my edits</button>}
        <span role="status">{said}</span>
      </div>
    </section>
  );
}
