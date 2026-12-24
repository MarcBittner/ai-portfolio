import { useState } from "react";
import type { ApiError, Settings, Tables } from "./api";

const LABELS: Record<string, [string, string]> = {
  calendar: ["Crew calendar", "Salesforce or DayBack bookings"],
  jobs: ["Jobs", "Acumatica projects: tons, site pin, day the site is ready"],
  tons_log: ["Daily tons", "FileMaker production log"],
  machines: ["Machine list", "which serial number runs with which crew"],
  readings: ["Machine readings", "Komtrax: hour meter and place at the end of the day"],
  time_off: ["Time off", "BambooHR, only the operators count"],
};

type Props = { tables: Tables; settings: Settings; error: ApiError | null; busy: boolean; onCheck: (t: Tables, s: Settings) => void; onClose: () => void };

export function OwnData({ tables, settings, error, busy, onCheck, onClose }: Props) {
  const [draft, setDraft] = useState(tables);
  const [today, setToday] = useState(settings.today);
  const read = async (name: string, file?: File) => { if (file) { const text = await file.text(); setDraft((d) => ({ ...d, [name]: text })); } };
  return (
    <section className="own">
      <h2>Use your own exports</h2>
      <p>Six CSV tables. Change a line here, or choose a file. They stay in this browser tab and go to the server only to be checked. It does not keep them.</p>
      <label className="field">Check the morning of <input type="date" value={today} onChange={(e) => setToday(e.target.value)} /></label>
      <div className="tables">{Object.keys(LABELS).map((name) => (
        <div key={name} className={error?.table === name ? "table bad" : "table"}>
          <label htmlFor={`t-${name}`}><strong>{LABELS[name][0]}</strong> <small>{LABELS[name][1]}</small></label>
          <textarea id={`t-${name}`} spellCheck={false} rows={7} value={draft[name] ?? ""} onChange={(e) => setDraft({ ...draft, [name]: e.target.value })} />
          <input type="file" accept=".csv,text/csv" aria-label={`File for ${LABELS[name][0]}`} onChange={(e) => void read(name, e.target.files?.[0])} />
        </div>))}</div>
      {error && <p className="stop" role="alert">{error.table && LABELS[error.table] ? <><strong>{LABELS[error.table][0]}, line {error.line}:</strong> </> : null}{error.message}</p>}
      <div className="row">
        <button className="go" disabled={busy || !today} onClick={() => onCheck(draft, { ...settings, today })}>Check these tables</button>
        <button className="quiet" onClick={onClose}>Close</button>
      </div>
    </section>
  );
}
