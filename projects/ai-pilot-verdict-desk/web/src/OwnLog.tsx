import { useState } from "react";
import { call, Refused } from "./api";
import type { Pilot } from "./types";
import { whole } from "./view";

const EXAMPLE = "pilot,case_id,case_type,member_group,reviewer,arm,minutes,rework_minutes,second_read";
const MAX = 2_900_000;

export function OwnLog({ onUse }: { onUse: (log: string, pilots: Pilot[]) => void }) {
  const [text, setText] = useState("");
  const [file, setFile] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [ready, setReady] = useState<{ rows: number; skipped: string[]; pilots: Pilot[] } | null>(null);
  const change = (s: string, from = "") => { setText(s); setFile(from); setReady(null); setErrors([]); };
  async function check() {
    setErrors([]); setReady(null);
    try { setReady(await call("/api/log/read", { log: text })); } catch (e) { setErrors((e as Refused).errors); }
  }
  async function pick(f: File | undefined) {
    if (!f) return;
    if (f.size > MAX) { change(""); setErrors(["That file is more than 3 MB. Send fewer rows or fewer columns."]); return; }
    change(await f.text(), f.name);
  }
  return (
    <section className="panel">
      <h2>Use your own case log</h2>
      <p>One row per case, with and without AI. Commas, semicolons or tabs. The first line names the columns:</p>
      <p className="scroll mono">{EXAMPLE}</p>
      <ul>
        <li><b>arm</b> is <code>ai</code> or <code>usual</code>. <b>reviewer</b> can be a code.</li>
        <li><b>rework_minutes</b> is time spent later to fix the case. Leave it empty for none.</li>
        <li><b>second_read</b> is <code>right</code> or <code>wrong</code> if someone checked the case, else empty.</li>
      </ul>
      <p>Leave out names, birth dates and member numbers. A log with such a column is refused. The server does not keep the log.
        {" "}<a href="/api/sample/log.csv">Download the sample log</a> to see the shape.</p>
      <label>Choose a CSV file <input type="file" accept=".csv,.txt,.tsv,text/csv" onChange={(e) => { void pick(e.target.files?.[0]); e.target.value = ""; }} /></label>
      {file ? <p>Using the file <b>{file}</b>, {whole(text.length / 1000)} KB. <button className="link" onClick={() => change("")}>Remove it</button></p> :
        <label>or paste the rows<textarea className="mono" wrap="off" rows={9} value={text} onChange={(e) => change(e.target.value)} /></label>}
      <div className="row"><button onClick={check} disabled={!text.trim()}>Check the log</button>
        {ready && <button onClick={() => onUse(text, ready.pilots)}>Decide on these {ready.pilots.length} {ready.pilots.length === 1 ? "pilot" : "pilots"}</button>}</div>
      {errors.length > 0 && <div role="alert">{errors.map((e) => <p key={e}>{e}</p>)}</div>}
      {ready && <>
        <p role="status">{whole(ready.rows)} cases can be used. Then set cases a year, staff cost and running cost for each pilot: they start at example values.</p>
        {ready.skipped.length > 0 && <details open><summary>{ready.skipped.length} rows are left out</summary>
          <ul>{ready.skipped.slice(0, 50).map((s) => <li key={s}>{s}</li>)}</ul></details>}
      </>}
    </section>
  );
}
