import { useState } from "react";
import type { Files } from "./api";

const BOXES: ["builds" | "edits" | "late", string, string][] = [
  ["builds", "Builds of the backing dataset", 'One CSV. The first column is "build", the time the build finished. The build with the latest time is the one from your branch.'],
  ["edits", "Edits", "One CSV with edit_id, edited_at, edited_by, key, property, value."],
  ["late", "Edits made since the export", "Same columns. May stay empty."],
];

export function OwnFiles({ files, use }: { files: Files; use: (f: Files) => void }) {
  const [draft, setDraft] = useState(files);
  const [bad, setBad] = useState("");
  const upload = async (key: keyof Files, f?: File) => {
    if (!f) return;
    if (f.size > 700_000) { setBad(`${f.name} is larger than 700 KB.`); return; }
    setBad("");
    const text = await f.text();
    setDraft((d) => ({ ...d, [key]: text }));
  };
  return (
    <section id="own">
      <h2>Your own files</h2>
      <p>Edit the text or choose files, then press the button. The text is sent to the server to be compared and is not kept. Up to 3000 rows and 20 columns.</p>
      <label className="key">Name of the key column <input value={draft.old_key} maxLength={100} onChange={(e) => setDraft({ ...draft, old_key: e.target.value })} /></label>
      {BOXES.map(([key, title, help]) => (
        <div key={key} className="box">
          <label htmlFor={"f-" + key}><b>{title}</b></label><small>{help}</small>
          <textarea id={"f-" + key} rows={6} spellCheck={false} value={draft[key]} onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} />
          <input type="file" accept=".csv,.txt" aria-label={`Choose a file for ${title.toLowerCase()}`} onChange={(e) => void upload(key, e.target.files?.[0])} />
        </div>))}
      {bad && <p className="error" role="alert">{bad}</p>}
      <button className="main" onClick={() => use(draft)}>Compare these files</button>
    </section>);
}
