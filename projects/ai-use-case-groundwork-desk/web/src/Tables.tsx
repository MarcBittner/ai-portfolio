import { useEffect, useState } from "react";
import { Refused, call } from "./api";
import type { Workbook } from "./types";

type Sheets = { team: string; groundwork: string; requests: string };
const LABEL: Record<keyof Sheets, [string, string]> = {
  requests: ["Requests", "data: Paid claims = train; use report, run, train or hosted. build: ML engineer 4; Clinical reviewer 2, in weeks and in order. groundwork: ids split by semicolons."],
  groundwork: ["Groundwork", "after: ids that must be done first. in progress: yes or empty. weeks: what is left."],
  team: ["Team", "One line for each role. weekly cost is used to judge a hire."],
};

export default function Tables({ wb, use }: { wb: Workbook; use: (next: Workbook) => Promise<void> }) {
  const [sheets, setSheets] = useState<Sheets | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [notes, setNotes] = useState<{ list: string[]; next: Workbook } | null>(null);

  useEffect(() => {
    call<Sheets>("/api/tables/export", wb).then(setSheets).catch((e) => setErrors(e instanceof Refused ? e.errors : [String(e)]));
  }, [wb]);

  const edit = (k: keyof Sheets, v: string) => { setSheets((s) => s && { ...s, [k]: v }); setNotes(null); };
  const check = async () => {
    setErrors([]); setNotes(null);
    try {
      const r = await call<{ workbook: Workbook; notes: string[] }>("/api/tables/import", { ...sheets, agreements: wb.agreements, settings: wb.settings });
      if (r.notes.length) setNotes({ list: r.notes, next: r.workbook });
      else await use(r.workbook);
    } catch (e) {
      setErrors(e instanceof Refused ? e.errors : [String(e)]);
    }
  };

  return (
    <section className="panel">
      <h2>Your data</h2>
      <p>Paste three tables from a spreadsheet, or edit these. Up to 12 requests and 40 groundwork lines. Nothing is stored on the server.</p>
      {sheets && (Object.keys(LABEL) as (keyof Sheets)[]).map((k) => (
        <div key={k}>
          <label><strong>{LABEL[k][0]}</strong> <span className="soft">{LABEL[k][1]}</span>
            <textarea className="mono" rows={k === "team" ? 6 : 11} wrap="off" value={sheets[k]} onChange={(e) => edit(k, e.target.value)} /></label>
          <label className="soft">Or open a CSV file <input type="file" accept=".csv,.tsv,.txt" onChange={async (e) => {
            const f = e.target.files?.[0];
            if (f) edit(k, f.size > 20000 ? "" : await f.text());
            if (f && f.size > 20000) setErrors([`${f.name} is larger than 20 KB.`]);
          }} /></label>
        </div>
      ))}
      <button onClick={() => void check()} disabled={!sheets}>Check and use this data</button>
      {errors.length > 0 && <div role="alert"><strong>Fix these first.</strong><ul>{errors.map((e) => <li key={e}>{e}</li>)}</ul></div>}
      {notes && <div className="moved"><ul>{notes.list.map((n) => <li key={n}>{n}</li>)}</ul>
        <button onClick={() => void use(notes.next)}>Use it with these assumptions</button></div>}
    </section>
  );
}
