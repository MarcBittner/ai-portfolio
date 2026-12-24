import { useState } from "react";
import type { File as Feedfile, Report, Sample } from "./types";

type Props = { sample: Sample; files: Feedfile[]; report: Report; locked: boolean; onFiles: (f: Feedfile[]) => void };

export function Files({ sample, files, report, locked, onFiles }: Props) {
  const [edit, setEdit] = useState<{ at: number; file: Feedfile } | null>(null);
  const [problem, setProblem] = useState("");
  const feed = sample.feeds.find((f) => f.id === edit?.file.feed);

  function save() {
    if (!edit) return;
    const name = edit.file.name.trim();
    if (!name) return setProblem("Give the file a name.");
    if (files.some((f, i) => i !== edit.at && f.name === name)) return setProblem("Another file tonight has this name.");
    if (edit.file.text.length > 200000) return setProblem("That is over 200,000 characters. Use a smaller sample.");
    const next = [...files];
    next[edit.at] = { ...edit.file, name };
    setEdit(null);
    onFiles(next);
  }

  async function upload(f: File | undefined) {
    if (!f || !edit) return;
    if (f.size > 200000) return setProblem("That file is over 200,000 characters. Use a smaller sample.");
    const text = await f.text();
    setProblem("");
    setEdit({ ...edit, file: { ...edit.file, name: f.name.slice(0, 80), text } });
  }

  return (
    <section id="files">
      <h2>4. Tonight's files, or your own</h2>
      <p>Edit a row, remove a file, or add one in the shape of any feed. Files stay in this browser. The server reads them for each run and keeps no copy.</p>
      <div className="scroll">
        <table className="files">
          <thead><tr><th>File, in order of arrival</th><th>Feed</th><th>Rows</th><th>Ready to load</th><th></th></tr></thead>
          <tbody>
            {files.map((f, i) => {
              const s = report.files.find((x) => x.name === f.name);
              return (
                <tr key={f.name}>
                  <td>{f.name}</td><td>{sample.feeds.find((x) => x.id === f.feed)?.label}</td><td data-label="Rows: ">{s?.rows ?? "…"}</td><td data-label="Ready to load: ">{s?.ready ?? "…"}</td>
                  <td className="row">
                    <button disabled={locked} aria-label={`Edit ${f.name}`} onClick={() => { setProblem(""); setEdit({ at: i, file: { ...f } }); }}>Edit</button>
                    <button disabled={locked} aria-label={`Remove ${f.name}`} onClick={() => { setEdit(null); onFiles(files.filter((_, n) => n !== i)); }}>Remove</button>
                  </td>
                </tr>);
            })}
          </tbody>
        </table>
      </div>
      {!edit && <button disabled={locked || files.length >= 20} onClick={() => { setProblem(""); setEdit({ at: files.length, file: { name: "my_file.csv", feed: "lab", text: "" } }); }}>Add a file</button>}
      {locked && <p><small>These files are loaded. Press Undo the load at the top to change them.</small></p>}
      {edit && !locked && (
        <div className="editor">
          <div className="row">
            <label>File name <input maxLength={80} value={edit.file.name} onChange={(e) => setEdit({ ...edit, file: { ...edit.file, name: e.target.value } })} /></label>
            <label>Feed <select value={edit.file.feed} onChange={(e) => setEdit({ ...edit, file: { ...edit.file, feed: e.target.value } })}>
              {sample.feeds.map((f) => <option key={f.id} value={f.id}>{f.label}</option>)}</select></label>
            <label>Read from disk <input type="file" accept=".csv,.json,.jsonl,.txt" onChange={(e) => upload(e.target.files?.[0])} /></label>
          </div>
          <p><small>{feed?.how}. CSV with a header, or one JSON object per line. Columns: {feed?.columns.join(", ")}.
            {feed?.dropped.length ? ` Never stored: ${feed.dropped.join(", ")}.` : ""}</small></p>
          <textarea aria-label="File content" rows={9} wrap="off" spellCheck={false} value={edit.file.text} onChange={(e) => setEdit({ ...edit, file: { ...edit.file, text: e.target.value } })} />
          {problem && <p className="error" role="alert">{problem}</p>}
          <div className="row"><button className="primary" onClick={save}>Save and rehearse</button><button onClick={() => setEdit(null)}>Cancel</button></div>
        </div>)}
      <details><summary>Show the {sample.earlier.length} earlier files behind production</summary>
        {sample.earlier.map((f) => <details key={f.name}><summary>{f.name}</summary><pre>{f.text}</pre></details>)}
      </details>
    </section>
  );
}
