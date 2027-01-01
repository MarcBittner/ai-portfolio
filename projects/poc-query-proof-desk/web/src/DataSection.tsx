import { useRef, useState } from "react";
import { loadDb, type Csvs } from "./engine/data";

const NAMES: (keyof Csvs)[] = ["employees", "trainings", "devices", "changes"];

export function DataSection({ csvs, notices, use }: { csvs: Csvs; notices: string[]; use: (c: Csvs) => number }) {
  const [table, setTable] = useState<keyof Csvs>("employees");
  const [draft, setDraft] = useState(csvs.employees);
  const [errors, setErrors] = useState<string[]>([]);
  const [said, setSaid] = useState("");
  const file = useRef<HTMLInputElement>(null);
  const open = (t: keyof Csvs) => { setTable(t); setDraft(csvs[t]); setErrors([]); setSaid(""); };
  const apply = () => {
    const next = { ...csvs, [table]: draft };
    const r = loadDb(next);
    setErrors(r.errors);
    if (!r.db) { setSaid(""); return; }
    const dropped = use(next);
    setSaid(`The ${table} table is in use.${dropped ? ` ${dropped} named people are not in it and were removed from section 3, over all three requests.` : ""}`);
  };
  const read = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > 400_000) { setErrors(["The file is larger than 400 KB."]); return; }
    try {
      setDraft(await f.text());
      setErrors([]);
      setSaid(`Press "Use this table" to check the file.`);
    } catch {
      setErrors(["The browser could not read this file."]);
    }
    file.current!.value = "";
  };
  return (
    <section id="data" tabIndex={-1}>
      <h2>6. The data, or your own</h2>
      <p>Edit a table, or paste a CSV export over it. The first row holds the column names, dates are YYYY-MM-DD, and extra columns become fields you can query. The table <b>changes</b> holds what will change, and when.</p>
      <div className="tabs small">{NAMES.map((t) => <button key={t} aria-pressed={t === table} onClick={() => open(t)}>{t}</button>)}</div>
      <textarea className="code csv" aria-label={`Table ${table} as CSV`} spellCheck={false} wrap="off" rows={12} value={draft} onChange={(e) => { setDraft(e.target.value); setSaid(""); }} />
      {errors.map((e) => <p className="bad" role="alert" key={e}>{e}</p>)}
      {notices.map((n) => <p className="warn" key={n}>{n}</p>)}
      <div className="row">
        <button onClick={apply}>Use this table</button>
        <label>Load a CSV file <input ref={file} type="file" accept=".csv,text/csv,text/plain" onChange={(e) => read(e.target.files?.[0])} /></label>
        <span role="status">{said}</span>
      </div>
    </section>
  );
}
