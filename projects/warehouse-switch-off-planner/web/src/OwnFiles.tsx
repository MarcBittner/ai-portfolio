import { useState } from "react";
import type { Files } from "./types";

type Props = { files: Files; problems: string[]; busy: boolean; onUse: (f: Files) => void };
const PARTS: { key: keyof Files; name: string; help: string; most: number }[] = [
  { key: "tables", name: "Tables", help: "CSV with the columns table, size_gb, area.", most: 200_000 },
  { key: "jobs", name: "SQL", help: "T-SQL. Put a line “-- job: name | nightly” above each job and “-- view” above each view.", most: 700_000 },
  { key: "log", name: "Query log", help: "CSV with the columns month, who, kind, runs, statement. Kind is reader for people and reports, system for monitors and backups.", most: 1_500_000 },
];

export function OwnFiles({ files, problems, busy, onUse }: Props) {
  const [text, setText] = useState(files);
  const [wrong, setWrong] = useState("");
  const load = async (key: keyof Files, most: number, file?: File) => {
    if (!file) return;
    if (file.size > most) { setWrong(`${file.name} is bigger than ${most / 1000} KB.`); return; }
    setWrong("");
    const read = await file.text();
    setText((t) => ({ ...t, [key]: read }));
  };
  return (
    <section>
      <h2>Plan your own warehouse</h2>
      <p>Paste or open the three files. They are sent to work out the plan and are not stored on the server. They stay in this browser until you reset.</p>
      {(wrong || problems.length > 0) && <div className="alarm" role="alert"><strong>The files were not used.</strong><ul>{(wrong ? [wrong] : problems).map((p) => <li key={p}>{p}</li>)}</ul></div>}
      {PARTS.map((p) => (
        <div className="own" key={p.key}><div><h3><label htmlFor={p.key}>{p.name}</label></h3><p>{p.help}</p>
          <label className="file">Open a file<input type="file" onChange={(e) => { void load(p.key, p.most, e.target.files?.[0]); e.target.value = ""; }} /></label></div>
          <textarea id={p.key} spellCheck={false} rows={9} value={text[p.key]} onChange={(e) => setText({ ...text, [p.key]: e.target.value })} /></div>))}
      <button className="main" disabled={busy} onClick={() => { setWrong(""); onUse(text); }}>Plan with these files</button>
    </section>
  );
}
