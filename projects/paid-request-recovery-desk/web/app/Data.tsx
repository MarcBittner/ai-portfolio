import { useEffect, useRef, useState } from "react";
import { call, Refused } from "../lib/api";
import type { Row, Settings, View } from "../lib/types";
import { COLUMNS, toCsv } from "../lib/view";
import type { Act } from "./page";

const NAMES: Record<string, string> = {
  accounts: "Client accounts", requests: "Form requests", deals: "CRM deals", payments: "Payments",
  projects: "Projects", invoices: "Invoices", emails: "Confirmation mails",
};
const MINUTES: [keyof Settings, string][] = [
  ["deal_minutes", "Request to CRM deal"],
  ["project_minutes", "Payment to project"],
  ["invoice_minutes", "Project to invoice"],
  ["email_minutes", "Project to confirmation"],
];

export function Data({ view, act, busy, fail }: { view: View; act: Act; busy: boolean; fail: (e: string[]) => void }) {
  const [table, setTable] = useState("requests");
  const [text, setText] = useState("");
  const [rules, setRules] = useState(view.settings);
  const [said, setSaid] = useState("");
  const told = useRef<HTMLParagraphElement>(null);
  useEffect(() => { if (said) told.current?.scrollIntoView({ block: "center" }); }, [said]);
  useEffect(() => setText(toCsv(table, view.tables[table])), [table, view]);
  useEffect(() => setRules(view.settings), [view]);

  const useRows = async () => {
    setSaid("");
    try {
      const { rows } = await call<{ rows: Row[] }>("/api/csv", { table, text });
      if (await act("/api/check", {}, { tables: { ...view.tables, [table]: rows }, journal: [] })) {
        setSaid(`${rows.length} ${rows.length === 1 ? "row" : "rows"} in ${NAMES[table]}. The log starts over. Open Broken requests to see the result.`);
      }
    } catch (e) {
      fail(e instanceof Refused ? e.errors : ["The rows could not be read."]);
    }
  };
  const applyRules = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaid("");
    if (await act("/api/check", {}, { settings: rules })) setSaid("Rules applied. Open Broken requests to see the result.");
  };
  const empty = async () => {
    setSaid("");
    const tables = Object.fromEntries(Object.keys(COLUMNS).map((t) => [t, []]));
    if (await act("/api/check", {}, { tables, journal: [] })) setSaid("All tables are empty. Paste your own exports, or press Reset sample data.");
  };
  const readFile = async (file?: File) => {
    if (!file) return;
    if (file.size > 2_000_000) return fail(["That file is over 2 MB. Export fewer rows."]);
    setText(await file.text());
    setSaid(`${file.name} is in the box. Nothing is used until you press Use these rows.`);
  };

  return (
    <>
      {said && <p className="fine" role="status" ref={told}>{said}</p>}
      <section>
        <h2>Rules</h2>
        <form onSubmit={applyRules} className="rules">
          <label>Check as of
            <input value={rules.as_of} onChange={(e) => setRules({ ...rules, as_of: e.target.value })} />
          </label>
          {MINUTES.map(([key, name]) => (
            <label key={key}>{name}, minutes allowed
              <input type="number" min={1} max={10080} required value={Number.isNaN(rules[key] as number) ? "" : rules[key]} onChange={(e) => setRules({ ...rules, [key]: e.target.valueAsNumber })} />
            </label>
          ))}
          <label className="wide">Language map: form code = name in the project system
            <textarea rows={6} value={rules.language_map} onChange={(e) => setRules({ ...rules, language_map: e.target.value })} />
          </label>
          <p className="small wide">Plain codes such as de or ja need no line. A code with a region or script does: without a line, no project is made. Try adding zh-Hant=ZH-TW.</p>
          <button className="main" disabled={busy}>Apply rules</button>
        </form>
      </section>
      <section>
        <h2>Exports</h2>
        <p>Edit the rows, paste your own, or open a CSV file. Column order does not matter, the names in the first line do.</p>
        <div className="row">
          <label>Export
            <select value={table} onChange={(e) => { setTable(e.target.value); setSaid(""); }}>
              {Object.keys(COLUMNS).map((t) => <option key={t} value={t}>{NAMES[t]} ({view.tables[t].length})</option>)}
            </select>
          </label>
          <label>Open a CSV file
            <input type="file" accept=".csv,text/csv" onChange={(e) => { void readFile(e.target.files?.[0]); e.target.value = ""; }} />
          </label>
        </div>
        <textarea className="csv" aria-label="Rows as CSV" rows={14} spellCheck={false} wrap="off" value={text} onChange={(e) => setText(e.target.value)} />
        <div className="row">
          <button className="main" disabled={busy} onClick={useRows}>Use these rows</button>
          <button disabled={busy} onClick={empty}>Empty all tables</button>
        </div>
      </section>
    </>
  );
}
