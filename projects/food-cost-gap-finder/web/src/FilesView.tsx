import { useState } from "react";
import { COLUMNS, FILE_NAMES, readWeek, type FileName, type Files } from "./week";

const ABOUT: Record<FileName, string> = {
  stores: "Each store and the warehouse that delivers to it.",
  items: "What is counted: its unit, usual cost for one unit, units in a counted case, and other names, split by a semicolon.",
  packs: "The shared list that turns one invoiced case into units. Warehouse is all, or the name of one warehouse.",
  invoices: "Invoice lines as they were entered.",
  orders: "What was ordered, with the invoice number once there is one.",
  transfers: "Food moved between stores, and whether each side posted it.",
  counts: "Opening and closing counts. The unit is the item's unit, or case.",
  sales: "How many of each dish the till sold.",
  recipes: "How much of an item one dish needs, in the item's unit.",
  waste: "The waste log.",
  notes: "What managers wrote in the log. This is the only file that leaves the browser, when you press Read the store notes.",
};

export function FilesView({ files, own, onUse }: { files: Files; own: boolean; onUse: (f: Files) => void }) {
  const [draft, setDraft] = useState(files);
  const [name, setName] = useState<FileName>("counts");
  const [problems, setProblems] = useState<string[] | null>(null);
  const changed = FILE_NAMES.filter((n) => draft[n] !== files[n]);
  const edit = (text: string) => { setDraft({ ...draft, [name]: text }); setProblems(null); };
  const take = async (list: FileList | null) => {
    const next = { ...draft }, odd: string[] = [];
    let last: FileName | null = null;
    for (const f of list ?? []) {
      const n = f.name.toLowerCase().replace(/\.(csv|txt)$/, "") as FileName;
      if (!FILE_NAMES.includes(n)) odd.push(`${f.name}: the name must be one of ${FILE_NAMES.map((x) => `${x}.csv`).join(", ")}`);
      else if (f.size > 2_000_000) odd.push(`${f.name}: the file is larger than 2 MB`);
      else { next[n] = await f.text(); last = n; }
    }
    setDraft(next);
    if (last) setName(last);
    setProblems(odd.length ? odd : null);
  };
  const use = () => {
    const r = readWeek(draft);
    if (r.week) onUse(draft); else setProblems(r.problems);
  };
  return (
    <section className="files">
      <h2>The files behind the week</h2>
      <p>Change a number and use it, or load your own exports with the same columns. {own ? "You are looking at your own files." : "You are looking at the sample week."} Using changed files starts over without corrections.</p>
      <div className="names" role="group" aria-label="Files">{FILE_NAMES.map((n) => <button key={n} aria-pressed={n === name} onClick={() => setName(n)}>{n}{changed.includes(n) ? " (changed)" : ""}</button>)}</div>
      <p><b>{name}.csv</b> {ABOUT[name]}<br /><small>Columns: {Object.keys(COLUMNS[name]).join(", ")}</small></p>
      <textarea aria-label={`${name}.csv`} rows={16} spellCheck={false} value={draft[name]} onChange={(e) => edit(e.target.value)} />
      <div className="row">
        <button className="go" disabled={!changed.length} onClick={use}>Check and use these files</button>
        <label className="upload">Load CSV files<input type="file" accept=".csv,.txt,text/csv" multiple onChange={(e) => { void take(e.target.files); e.target.value = ""; }} /></label>
        {changed.length > 0 && <button onClick={() => { setDraft(files); setProblems(null); }}>Drop my changes</button>}
      </div>
      {problems && <div className="stop" role="alert"><b>{problems.length} thing{problems.length > 1 ? "s" : ""} to fix first. Nothing was changed.</b><ul>{problems.slice(0, 12).map((p) => <li key={p}>{p}</li>)}</ul>{problems.length > 12 && <p>and {problems.length - 12} more</p>}</div>}
    </section>
  );
}
