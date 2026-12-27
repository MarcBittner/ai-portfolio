import { useRef, useState } from "react";
import { Copy } from "./Copy.tsx";
import type { Fault, Files, Key } from "./types.ts";

const ABOUT: Record<Key, string> = {
  inventory: "Hosts in the groups controller, login and compute, each with ansible_host. More groups are fine.",
  slurm: "Read for the ports, MpiDefault, the accounting host and the node names.",
  openmpi: "Read for the port ranges of Open MPI 4. Leave it empty if you have none.",
  services: "Everything else that has to reach these hosts. From is a group, a host, a network or any. Ports may be the word ephemeral.",
  compute: "The input rules you want to load on the compute nodes.",
  login: "The input rules you want to load on the login hosts.",
  controller: "The input rules you want to load on the controller.",
  jobs: "The jobs that run now. Leave it empty if there are none.",
};
const SQUEUE = 'squeue -t R -o "%A|%j|%B|%N|%e"';

export function FilesPage({ mine, type, unchecked, names, faults, error, busy, check }: {
  mine: Files; type: (f: Files) => void; unchecked: boolean; names: Record<Key, string>; faults: Fault[]; error: string; busy: boolean; check: (f: Files) => void;
}) {
  const [open, setOpen] = useState<Key>(faults[0]?.file ?? "slurm");
  const [read, setRead] = useState("");
  const box = useRef<HTMLTextAreaElement>(null);
  const keys = Object.keys(names) as Key[];

  function go(f: Fault) {
    setOpen(f.file);
    setTimeout(() => {
      const el = box.current;
      if (!el) return;
      const lines = el.value.split("\n");
      const from = lines.slice(0, f.line - 1).reduce((n, l) => n + l.length + 1, 0);
      el.focus();
      el.setSelectionRange(from, from + (lines[f.line - 1]?.length ?? 0));
      el.scrollTop = Math.max(0, (f.line - 4) * 22);
    });
  }

  async function upload(file: File | undefined) {
    if (!file) return;
    if (file.size > 300_000) return setRead(`${file.name} is larger than 300 KB.`);
    const text = await file.text();
    type({ ...mine, [open]: text });
    setRead(`${file.name} is in the box.`);
  }

  return (
    <main className="files">
      <section>
        <h1>Your cluster's files</h1>
        <p className="text">Paste or upload what your cluster has, one file at a time. The server checks the files and keeps none of them. This browser tab holds them until you close it.</p>
        <div className="tabs" role="group" aria-label="Files">
          {keys.map((k) => <button key={k} aria-pressed={k === open} className={faults.some((f) => f.file === k) ? "faulty" : ""} onClick={() => { setOpen(k); setRead(""); }}>{names[k]}</button>)}
        </div>
        <label htmlFor="text">{ABOUT[open]}</label>
        {open === "jobs" && <p><code>{SQUEUE}</code> <Copy text={SQUEUE} label="Copy the command" /></p>}
        <textarea id="text" ref={box} rows={18} spellCheck={false} wrap="off" value={mine[open]} onChange={(e) => type({ ...mine, [open]: e.target.value })} />
        <div className="actions">
          <button className="main" disabled={busy} onClick={() => check(mine)}>{busy ? "Checking" : "Check these files"}</button>
          <label className="upload">Upload {names[open]}<input type="file" onChange={(e) => { void upload(e.target.files?.[0]); e.target.value = ""; }} /></label>
          <span role="status">{read}{unchecked && !error && " Your changes are not checked yet."}</span>
        </div>
        {(error || faults.length > 0) && <div role="alert" className="faults">
          <p className="bad">{error}</p>
          <ul>{faults.map((f, i) => <li key={i}><button className="plain" onClick={() => go(f)}>{f.name}, line {f.line}</button> {f.text}</li>)}</ul>
        </div>}
      </section>
    </main>
  );
}
