import { useEffect, useState } from "react";
import { save } from "./TicketPanel";
import type { Files } from "./types";
import { merge } from "./view";

export function Exports({ files, names, onCheck }: { files: Files; names: string[]; onCheck: (f: Files) => Promise<void> }) {
  const [draft, setDraft] = useState(files);
  const [name, setName] = useState("walls.csv");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => setDraft(files), [files]);
  const edited = names.filter((n) => draft[n] !== files[n]);

  async function check(next: Files, note = "") {
    setBusy(true);
    setMessage(note);
    try {
      await onCheck(next);
    } catch (e) {
      setMessage(`${note} ${(e as Error).message}`.trim());
      const bad = names.find((n) => (e as Error).message.startsWith(n));
      if (bad) setName(bad);
    }
    setBusy(false);
  }

  async function upload(list: FileList) {
    const uploads = await Promise.all([...list].map(async (f) => ({ name: f.name, text: await f.text() })));
    const { files: next, refused } = merge(draft, uploads, names);
    setDraft(next);
    if (refused.length === uploads.length) setMessage(`Not used: ${refused.join(", ")}. Name each file like one in the list.`);
    else await check(next, refused.length ? `Not used: ${refused.join(", ")}.` : "");
  }

  return (
    <section className="panel" id="exports">
      <h2>The exports, and your own</h2>
      <p className="hint">Change a row or load your own files. The result opens as its own tab, and the sample stays as it was. A file you do not load keeps the content shown here.</p>
      <div className="row">
        <label>File{" "}
          <select value={name} onChange={(e) => setName(e.target.value)}>
            {names.map((n) => <option key={n} value={n}>{n}{edited.includes(n) ? " (edited)" : ""}</option>)}
          </select>
        </label>
        <button disabled={busy || !edited.length} onClick={() => check(draft)}>Check these exports</button>
        <label className="upload">Load files
          <input type="file" multiple accept=".csv,.json,.jsonl" disabled={busy} onChange={(e) => { if (e.target.files?.length) void upload(e.target.files); e.target.value = ""; }} />
        </label>
        <button className="quiet" onClick={() => save("exports.json", JSON.stringify({ files: draft }, null, 2))}>Download all</button>
      </div>
      {message && <p role="alert">{message}</p>}
      <textarea aria-label={`Content of ${name}`} spellCheck={false} wrap="off" rows={12} value={draft[name] ?? ""} onChange={(e) => setDraft({ ...draft, [name]: e.target.value })} />
    </section>
  );
}
