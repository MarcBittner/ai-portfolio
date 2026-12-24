import { useState } from "react";
import { CLAIM_COLUMNS, claimsToCsv, LOG_COLUMNS, MAX_CHARS, toCsv } from "./parse";
import { readOwn, type Own, type State } from "./store";

const MEANING: [string, string][] = [
  ["task", "The kind of work, spelled the same in both tables"], ["person", "A code. Use no real names"],
  ["week", "1, 2, 3 and so on, with weeks from before AI started"], ["items", "Items done that week"],
  ["minutes", "Working time on them, corrections included"], ["returned", "Items sent back by a reviewer or customer"],
  ["ai_items", "Items done with AI"],
];

function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function Box({ label, value, onChange, errors, rows }: { label: string; value: string; onChange: (s: string) => void; errors: string[]; rows: number }) {
  const [fault, setFault] = useState("");
  async function open(file: File | undefined) {
    if (!file) return;
    if (file.size > MAX_CHARS) return setFault("This file is over 2 MB. Use fewer weeks or fewer tasks.");
    const text = await file.text().catch(() => "\0");
    if (text.includes("\0")) return setFault("This is not a text table. Save the sheet as CSV first.");
    setFault("");
    onChange(text);
  }
  return (
    <section>
      <h2>{label}</h2>
      <textarea aria-label={label} rows={rows} value={value} spellCheck={false} wrap="off" onChange={(e) => onChange(e.target.value)} />
      <label className="file">Or open a CSV file <input type="file" accept=".csv,.tsv,.txt,text/csv,text/plain"
        onChange={(e) => { void open(e.target.files?.[0]); e.target.value = ""; }} /></label>
      {fault && <p className="warn" role="alert">{fault}</p>}
      {errors.length > 0 && <ul className="warn" role="alert">{errors.map((e) => <li key={e}>{e}</li>)}</ul>}
    </section>
  );
}

export function DataPage({ state, use }: { state: State; use: (own: Own, r: ReturnType<typeof readOwn>) => void }) {
  const [claims, setClaims] = useState(() => state.own?.claims ?? claimsToCsv(state.claims));
  const [log, setLog] = useState(() => state.own?.log ?? toCsv(state.rows));
  const [errors, setErrors] = useState<{ claims: string[]; log: string[] }>({ claims: [], log: [] });
  function check() {
    const own = { claims, log };
    const r = readOwn(own);
    setErrors({ claims: r.claimErrors, log: r.logErrors });
    if (!r.claimErrors.length && !r.logErrors.length) use(own, r);
  }
  const bad = errors.claims.length + errors.log.length > 0;
  return (
    <>
      <h1>Check your own claims</h1>
      <p className="lead">Two tables, pasted from a spreadsheet. The boxes hold the tables in use now, so you can also change one number and check again. Both stay in this browser tab.</p>
      <p className="actions">
        <button onClick={check}>Check and use these tables</button>
        <button className="second" onClick={() => download("claims-table.csv", claims)}>Save the claims as a file</button>
        <button className="second" onClick={() => download("work-log.csv", log)}>Save the log as a file</button>
      </p>
      {bad && <p className="warn" role="alert">Not used yet. Correct the lines named below. The other pages still show the earlier tables.</p>}
      <Box label="Claims" value={claims} onChange={setClaims} errors={errors.claims} rows={10} />
      <p className="note">Columns: {CLAIM_COLUMNS.join(", ")}. Hours are for four weeks. Connector is approved, open (still in review) or none. Several claims on one task go on several lines.</p>
      <Box label="Work log" value={log} onChange={setLog} errors={errors.log} rows={14} />
      <p className="note">Columns: {LOG_COLUMNS.join(", ")}. One line for each person, task and week.</p>
      <div className="scroll"><table><tbody>{MEANING.map(([k, v]) => <tr key={k}><td><code>{k}</code></td><td>{v}</td></tr>)}</tbody></table></div>
    </>
  );
}
