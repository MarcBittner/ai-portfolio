import { useState } from "react";
import type { Rules } from "./engine/model";
import { HEADERS, TABLE_NAMES, type TableKey } from "./engine/parse";
import { FIELDS, type Field } from "./engine/rules";
import type { Saved } from "./state";

type Props = { saved: Saved; setTable: (k: TableKey, csv: string) => string[]; setRule: (k: keyof Rules, x: number) => string };

export function DataPanel({ saved, setTable, setRule }: Props) {
  const [tab, setTab] = useState<TableKey>("runs");
  return (
    <section>
      <h2>Your data and rules</h2>
      <p className="hint">Edit a table, or paste your own from a spreadsheet. It stays in this browser and is not sent anywhere.</p>
      <div className="tabs">
        {(Object.keys(TABLE_NAMES) as TableKey[]).map((k) => <button key={k} aria-pressed={k === tab} className="quiet" onClick={() => setTab(k)}>{TABLE_NAMES[k]}</button>)}
      </div>
      <TableEdit key={`${tab}:${saved.tables[tab]}`} tab={tab} csv={saved.tables[tab]} use={(csv) => setTable(tab, csv)} />
      {FIELDS.map((g) => (
        <fieldset key={g.title}><legend>{g.title}</legend>
          {g.fields.map((f) => <RuleEdit key={f.key} f={f} value={saved.rules[f.key]} set={(x) => setRule(f.key, x)} />)}
        </fieldset>
      ))}
    </section>
  );
}

function TableEdit({ tab, csv, use }: { tab: TableKey; csv: string; use: (csv: string) => string[] }) {
  const [draft, setDraft] = useState(csv);
  const [errors, setErrors] = useState<string[]>([]);
  return (
    <div>
      <label className="area">Columns: <code>{HEADERS[tab]}</code>
        <textarea spellCheck={false} rows={Math.min(12, csv.split("\n").length + 1)} value={draft} maxLength={20000} onChange={(e) => setDraft(e.target.value)} />
      </label>
      {tab === "tests" && <p className="hint">measures is isp, kwh or mass. more_runs adds runs. new_meter_pct is the meter error after the test, in percent.</p>}
      <button disabled={draft === csv} onClick={() => setErrors(use(draft))}>Use this table</button>
      {errors.length > 0 && <div className="error" role="alert"><p>Not used yet. The page still shows the last good table.</p><ul>{errors.slice(0, 8).map((e, i) => <li key={i}>{e}</li>)}{errors.length > 8 && <li>and {errors.length - 8} more</li>}</ul></div>}
    </div>
  );
}

function RuleEdit({ f, value, set }: { f: Field; value: number; set: (x: number) => string }) {
  const [draft, setDraft] = useState(String(value));
  const [error, setError] = useState("");
  return (
    <label className="rule">{f.label}
      <span><input inputMode="decimal" value={draft} maxLength={12} aria-invalid={!!error} onChange={(e) => {
        const raw = e.target.value;
        setDraft(raw);
        const x = Number(raw);
        if (raw.trim() === "" || !Number.isFinite(x) || x < f.min || x > f.max) setError(`Use a number from ${f.min} to ${f.max}. Still using ${value}.`);
        else { const why = set(x); setError(why && `${why} Still using ${value}.`); }
      }} /> {f.unit}</span>
      {error && <small className="error" role="alert">{error}</small>}
    </label>
  );
}
