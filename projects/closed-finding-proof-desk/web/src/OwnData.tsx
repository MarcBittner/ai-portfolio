import { useEffect, useState } from "react";
import type { FileName, Files } from "./types";

const COLUMNS: Record<FileName, string> = {
  tickets: "ticket, asset, vuln, title, severity, source_severity, check (auth | remote | manual), opened, " +
    "status (open | closed | accepted), closed, reason (fixed | false_positive | retired), kev_listed",
  scans: "date, asset, login (yes | failed | none), found (ids separated by spaces). One row per asset per run.",
  assets: "asset, team, pci (yes | no), retired",
  exceptions: "ticket, approver (director | vp | ciso), approved, expires, control",
  retests: "ticket, date, result (pass | fail)",
};
const MAX_CHARS = 300_000;

export function OwnData({ files, onCheck }: { files: Files; onCheck: (files: Files) => void }) {
  const [draft, setDraft] = useState(files);
  const [tooBig, setTooBig] = useState("");
  useEffect(() => setDraft(files), [files]);

  async function upload(name: FileName, file: File | undefined) {
    if (!file) return;
    if (file.size > MAX_CHARS) return setTooBig(`${file.name} is over 300 KB.`);
    setTooBig("");
    const text = await file.text();
    setDraft((d) => ({ ...d, [name]: text }));
  }

  function check() {
    const long = (Object.keys(draft) as FileName[]).find((name) => draft[name].length > MAX_CHARS);
    if (long) return setTooBig(`${long}.csv is over 300,000 characters. Nothing was checked.`);
    setTooBig("");
    onCheck(draft);
  }

  return (
    <details className="panel" id="own">
      <summary>Check your own exports</summary>
      <p className="muted">
        Paste or upload five CSV files. The boxes hold the current data as an example of the format. Scans, assets, exceptions and retests may be just the header line. Files are read for this answer only and not stored. Set the report date above.
      </p>
      {(Object.keys(COLUMNS) as FileName[]).map((name) => (
        <div key={name} className="file">
          <label htmlFor={`text-${name}`}><strong>{name}.csv</strong></label>
          <span className="muted">{COLUMNS[name]}</span>
          <input type="file" accept=".csv,text/csv" aria-label={`Upload ${name}.csv`}
            onChange={(e) => { void upload(name, e.target.files?.[0]); e.target.value = ""; }} />
          <textarea id={`text-${name}`} rows={5} spellCheck={false} value={draft[name]}
            onChange={(e) => setDraft({ ...draft, [name]: e.target.value })} />
        </div>
      ))}
      {tooBig && <p role="alert">{tooBig}</p>}
      <button onClick={check}>Check my exports</button>
    </details>
  );
}
