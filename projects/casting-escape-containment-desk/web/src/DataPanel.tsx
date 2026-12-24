import { useState } from "react";
import { COLUMNS, fromCsv, TABLES, toCsv, type Table } from "./core/csv";
import type { Dataset } from "./core/types";

const ABOUT: Record<Table, string> = {
  blades: "One line per blade, with the batch it shared at every step. location is in_house or shipped.",
  inspections: "after_step is the last step done before the inspection: heat, shell, furnace, hip or heat_treat.",
  checks: "The station's own checks, such as the image quality check. A fail voids accepts back to the last pass.",
  capability: "The detection study: known defects found (hits) out of known defects shown (trials).",
  causes: "Which steps can cause each defect, from your failure mode sheet.",
  orders: "Orders for Monday, and what each costs if it is late.",
};

export function DataPanel({ ds, onUse, onClose }: { ds: Dataset; onUse: (d: Dataset) => void; onClose: () => void }) {
  const [texts, setTexts] = useState(() => toCsv(ds));
  const [table, setTable] = useState<Table>("blades");
  const [errors, setErrors] = useState<string[]>([]);
  const put = (v: string) => setTexts({ ...texts, [table]: v });
  const use = () => {
    const r = fromCsv(texts);
    setErrors(r.errors);
    if (r.data) onUse(r.data);
  };
  return (
    <section className="panel" aria-label="Your data">
      <div className="row between"><h2>Your data</h2><button className="quiet" onClick={onClose}>Close</button></div>
      <p className="soft">Six CSV tables. Edit, paste or open a file for each, then press Use this data. Everything stays in this browser tab.</p>
      <div className="row tabs">
        {TABLES.map((t) => <button key={t} className="quiet" aria-pressed={t === table} onClick={() => setTable(t)}>{t}</button>)}
      </div>
      <p>{ABOUT[table]} <span className="soft">Columns: {COLUMNS[table].join(", ")}.</span></p>
      <textarea aria-label={`${table} as CSV`} spellCheck={false} rows={12} value={texts[table]} onChange={(e) => put(e.target.value)} />
      <div className="row">
        <input type="file" accept=".csv,text/csv,text/plain" aria-label={`Open a CSV file for ${table}`} onChange={async (e) => {
          const input = e.target;
          const f = input.files?.[0];
          if (!f) return;
          if (f.size > 2_000_000) setErrors(["The file is larger than 2 MB."]);
          else put(await f.text());
          input.value = "";
        }} />
        <button onClick={use}>Use this data</button>
      </div>
      {errors.length > 0 && <ul className="errors" role="alert">{errors.map((e, i) => <li key={i}>{e}</li>)}</ul>}
    </section>
  );
}
