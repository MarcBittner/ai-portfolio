import { useEffect, useState } from "react";
import type { TabProps } from "./App";
import { replaceFile } from "./core/desk";
import { FILE_NAME, MAX_CHARS } from "./core/read";
import type { FileKey } from "./core/types";
import { plural } from "./ui";

export function Exports({ desk, state, change }: TabProps) {
  const [file, setFile] = useState<FileKey>("payroll");
  const [draft, setDraft] = useState(state.texts[file]);
  const [note, setNote] = useState("");
  useEffect(() => setDraft(state.texts[file]), [file, state.texts]);
  const problems = desk.data.problems.filter((p) => p.file === file);
  return (
    <section>
      <h2>Use your own exports</h2>
      <p>Paste or open a CSV for any of the five files, or change a line of the sample. The first line holds the column names. Then set the dates on the Rules page. The files are read in this tab and are not sent anywhere.</p>
      <div className="chips" role="group" aria-label="File">{(Object.keys(FILE_NAME) as FileKey[]).map((f) => <button key={f} aria-pressed={f === file} onClick={() => { setFile(f); setNote(""); }}>{FILE_NAME[f]}</button>)}</div>
      <textarea aria-label={`${FILE_NAME[file]} as CSV`} spellCheck={false} rows={16} wrap="off" value={draft} onChange={(e) => { setDraft(e.target.value); setNote(""); }} />
      <div className="row">
        <button className="main" disabled={draft === state.texts[file]} onClick={() => { if (change((s) => replaceFile(s, file, draft))) setNote("In use. The advice on the Load decision page is worked out again."); }}>Use this {FILE_NAME[file].toLowerCase()}</button>
        <label className="upload">Open a CSV file<input type="file" accept=".csv,.txt,.tsv,text/csv" onChange={async (e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (!f) return;
          if (f.size > MAX_CHARS) return setNote("That file is larger than 1 MB.");
          const text = await f.text();
          if (text.includes("\u0000")) return setNote("That is not a text file. Save the sheet as CSV first.");
          setDraft(text); setNote(`${f.name} is in the box. Press "Use this ${FILE_NAME[file].toLowerCase()}" to use it.`);
        }} /></label>
        <button disabled={draft === state.texts[file]} onClick={() => setDraft(state.texts[file])}>Undo edits</button>
      </div>
      {note && <p role="status">{note}</p>}
      <h3>{problems.length ? `${plural(problems.length, "note")} on the file in use` : "Every value in the file in use could be read"}</h3>
      <ul className="plain">{problems.slice(0, 50).map((p) => <li key={p.line + p.text}>Line {p.line} {p.text}.</li>)}</ul>
      {problems.length > 50 && <p>And {problems.length - 50} more.</p>}
    </section>
  );
}
