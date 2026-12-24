import { useState } from "react";
import type { TableName, Tables } from "./types";

const HELP: Record<TableName, string> = {
  releases: "One line per release. Several changed flows with | between them. State is shipped or waiting.",
  results: "One line per test and release: passed, failed, passed on rerun, blocked or not run.",
  escapes: "One line per defect found in production, with the release that brought it and the hours it took.",
};
const NAMES = Object.keys(HELP) as TableName[];

export function DataBox({ tables, onApply }: { tables: Tables; onApply: (t: Tables) => Promise<string[]> }) {
  const [draft, setDraft] = useState(tables);
  const [errors, setErrors] = useState<string[]>([]);
  const [open, setOpen] = useState<TableName>("releases");
  return (
    <section>
      <h2>Your own quarter</h2>
      <p>Three exports as CSV: edit, paste or open a file. Names of patients or staff are not needed.</p>
      <div className="row" role="tablist">
        {NAMES.map((n) => <button key={n} role="tab" className="preset" aria-selected={open === n} aria-pressed={open === n} onClick={() => setOpen(n)}>{n[0]!.toUpperCase() + n.slice(1)}</button>)}
      </div>
      <p className="hint">{HELP[open]}</p>
      <textarea aria-label={`${open} as CSV`} spellCheck={false} rows={10} wrap="off" value={draft[open]}
        onChange={(e) => setDraft({ ...draft, [open]: e.target.value })} />
      <div className="row">
        <label className="file">Open a CSV file for {open} <input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={async (e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (!file) return;
          const name = open;
          if (file.size > 2_000_000) return setErrors([`${file.name} is more than 2 MB.`]);
          const text = await file.text();
          setErrors([]);
          setDraft((d) => ({ ...d, [name]: text }));
        }} /></label>
        <button className="main" onClick={async () => setErrors(await onApply(draft))}>Replay this data</button>
      </div>
      {errors.length > 0 && <div className="errors" role="alert"><p><b>Nothing was changed.</b></p>{errors.map((e) => <p key={e}>{e}</p>)}</div>}
    </section>
  );
}
