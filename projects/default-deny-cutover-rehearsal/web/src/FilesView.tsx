import { useState } from "react";
import type { Files } from "./types";
import { changed } from "./view";

const ABOUT: Record<string, string> = {
  "plan.yaml": "Waves, segments and the services that must keep working",
  "flows.csv": "Connections per day from your flow collector",
  cfg: "Cisco ASA running-config. The remark 'cutover wave 2' marks the permit under it for removal in wave 2",
  json: "Security groups as the AWS or Azure command line prints them, with a few lines on where the network attaches",
};

export function FilesView({ files, running, busy, onChange, onRun, onDrop, onRunning }: {
  files: Files; running: Files; busy: boolean; onChange: (f: Files) => void; onRun: () => void; onDrop: () => void; onRunning: () => void;
}) {
  const names = Object.keys(files);
  const [open, setOpen] = useState(names[1] ?? names[0] ?? "");
  const [said, setSaid] = useState("");
  const shown = files[open] === undefined ? names[0] ?? "" : open;
  const edited = changed(running, files);

  async function add(list: FileList | null) {
    const next = { ...files };
    for (const f of Array.from(list ?? [])) {
      if (f.size > 1_500_000) { setSaid(`${f.name} is larger than 1.5 MB.`); return; }
      next[f.name] = await f.text();
    }
    const last = list?.[list.length - 1]?.name;
    if (last) { onChange(next); setOpen(last); setSaid(`${last} is open. Press Rehearse these files.`); }
  }

  return (
    <section id="files" aria-label="Files">
      <h2>The files behind it, or your own</h2>
      <p>Edit a file here or open your own. They stay in this browser and go to the server only for the calculation, which keeps nothing. Take real names and addresses out first.</p>
      <div className="chips" role="group" aria-label="File">
        {names.map((n) => <button key={n} className="chip" aria-pressed={n === shown} onClick={() => setOpen(n)}>{n}{edited.includes(n) ? " *" : ""}</button>)}
      </div>
      {shown && <>
        <p className="note">{ABOUT[shown] ?? ABOUT[shown.split(".").pop() ?? ""] ?? ""}</p>
        <textarea aria-label={`Text of ${shown}`} spellCheck={false} wrap="off" value={files[shown]} onChange={(e) => onChange({ ...files, [shown]: e.target.value })} />
      </>}
      <div className="row">
        <button className="main" disabled={busy} onClick={onRun}>Rehearse these files</button>
        <label className="button">Open files<input type="file" multiple accept=".cfg,.json,.yaml,.csv" onChange={(e) => { void add(e.target.files); e.target.value = ""; }} /></label>
        <button disabled={!shown || names.length < 2} onClick={() => { const next = { ...files }; delete next[shown]; onChange(next); setSaid(`${shown} is taken out.`); }}>Take out {shown}</button>
        <button disabled={!edited.length || busy} onClick={() => { onDrop(); setSaid("The draft is gone. These are the running files again."); }}>Drop the draft</button>
        <button disabled={!edited.length} onClick={() => { onRunning(); setSaid("The next change script starts from these files."); }}>Use these files as running</button>
        <span role="status">{said}</span>
      </div>
      <p className="note">{edited.length ? `* differs from the running file: ${edited.join(", ")}` : "These are the running files. Nothing is changed yet."}</p>
    </section>
  );
}
