import { useMemo, useState } from "react";
import type { Edit } from "./App";
import { COLUMNS, Problems, readTables, writeTable, type TableName } from "./tables";
import type { Data, Rules } from "./types";

const ABOUT: Record<TableName, string> = {
  gates: "One line for each booked test. crew_rate is the cost of an idle test hour, mobilise the cost to bring the crew once, late_day the cost of a working day late.",
  tests: "needs lists point ids with spaces between them. A star at the end takes all that start the same way. after lists the tests that must pass first.",
  parts: "Controllers, gateways and servers. behind is the next part on the way to the operator's screen. lane is the skill needed to work on it.",
  points: "The check sheet. field is the value measured at the device, screen the value the operator sees. kind is analog or state.",
  changes: "Downloads, map reloads and restores after the start of checking. touched lists point ids. compare is yes only when a before/after report is on file.",
  people: "certified lists lanes, with the date if it matters: PLC@2026-03-01. home and send_to are gate ids.",
};
const RULES: [keyof Rules, string][] = [
  ["tolerancePct", "Allowed difference, % of span"], ["recheckMinutes", "Minutes for a recheck"], ["setupHours", "Set-up hours at each controller"], ["fixHours", "Hours for a correction"],
  ["traineePace", "Pace of a trainee, 0 to 1"], ["travelDays", "Working days lost to travel"], ["travelCost", "Cost of a trip"],
];
const tables = Object.keys(COLUMNS) as TableName[];
const all = (d: Data) => Object.fromEntries(tables.map((t) => [t, writeTable(d, t)])) as Record<TableName, string>;

/** What the reader has typed but not used yet. The page keeps it while they look at another tab. */
export interface Draft { texts: Record<TableName, string>; today: string; rules: Record<keyof Rules, string> }

export function YourData({ data, edit, draft, setDraft }: { data: Data; edit: Edit; draft: Draft | null; setDraft: (d: Draft) => void }) {
  const inUse = useMemo((): Draft => ({
    texts: all(data), today: data.today, rules: Object.fromEntries(RULES.map(([k]) => [k, String(data.rules[k])])) as Record<keyof Rules, string>,
  }), [data]);
  const shown = draft ?? inUse, { texts, today, rules } = shown;
  const change = (more: Partial<Draft>) => { setDraft({ ...shown, ...more }); setDone(false); };
  const [table, setTable] = useState<TableName>("points");
  const [errors, setErrors] = useState<string[]>([]);
  const [done, setDone] = useState(false);
  const set = (text: string) => change({ texts: { ...texts, [table]: text } });

  const use = () => {
    setDone(false);
    const parsed = Object.fromEntries(RULES.map(([k]) => [k, rules[k].trim() === "" ? NaN : Number(rules[k])])) as unknown as Rules;
    try {
      const next = readTables({ ...data, today: today.trim(), rules: parsed }, texts);
      const found = edit("Your tables are in use.", next);
      setErrors(found);
      setDone(!found.length);
    } catch (e) {
      if (!(e instanceof Problems)) throw e;
      setErrors(e.list);
    }
  };
  const download = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([texts[table]], { type: "text/csv" }));
    a.download = `${table}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };

  return (
    <>
      <div className="ask">
        <h1>Try it on your own gates</h1>
        <p>Six tables, as CSV or pasted from a spreadsheet. They name each other, so change what you need and then press <b>Use these tables</b>: all six are checked together. Nothing is sent anywhere.</p>
      </div>
      <section className="panel">
        <div className="row">
          <label>Table <select value={table} onChange={(e) => setTable(e.target.value as TableName)}>{tables.map((t) => <option key={t}>{t}</option>)}</select></label>
          <label className="file">Open file <input type="file" accept=".csv,.tsv,.txt" onChange={async (e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) set(await f.text()); }} /></label>
          <button onClick={download}>Download this table</button>
        </div>
        <p>{ABOUT[table]}</p>
        <textarea aria-label={`Table ${table}`} rows={14} value={texts[table]} onChange={(e) => set(e.target.value)} spellCheck={false} wrap="off" />
        <h3>Standards</h3>
        <div className="fields">
          <label>Today <input value={today} onChange={(e) => change({ today: e.target.value })} size={10} /></label>
          {RULES.map(([k, name]) => <label key={k}>{name} <input inputMode="decimal" value={rules[k]} onChange={(e) => change({ rules: { ...rules, [k]: e.target.value } })} size={6} /></label>)}
        </div>
        {errors.length > 0 && <div className="warn" role="alert"><b>Not used. The plan is unchanged.</b><ul>{errors.slice(0, 12).map((e, i) => <li key={i}>{e}</li>)}</ul>{errors.length > 12 && `And ${errors.length - 12} more.`}</div>}
        {done && <p className="ok">In use. Open Test gates for the result.</p>}
        <button className="main" onClick={use}>Use these tables</button>
      </section>
    </>
  );
}
