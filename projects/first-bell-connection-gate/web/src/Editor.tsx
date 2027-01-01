import { useEffect, useRef, useState } from "react";
import type { Files } from "./types";

interface Props {
  work: { files: Files; base: Files | null }; busy: boolean; replace: (files: Files, base?: Files | null) => void;
}

const KIND = /\.(ya?ml|tf|csv)$/;

export function Editor({ work, busy, replace }: Props) {
  const [draft, setDraft] = useState(work.files);
  const [open, setOpen] = useState("");
  const [name, setName] = useState("");
  const [say, setSay] = useState("");
  const pick = useRef<HTMLInputElement>(null);
  useEffect(() => { setDraft(work.files); setSay(""); }, [work.files]);

  const names = Object.keys(draft).sort();
  const here = names.includes(open) ? open : (names.find((n) => n !== "" && draft[n] !== work.base?.[n]) ?? names[0] ?? "");
  const dirty = JSON.stringify(draft) !== JSON.stringify(work.files);

  const add = () => {
    const n = name.trim();
    if (!KIND.test(n)) return setSay("A file name must end in .yaml, .yml, .tf or .csv.");
    if (n in draft) return setSay("A file with that name is here already.");
    setDraft({ ...draft, [n]: "" });
    setOpen(n);
    setName("");
    setSay("");
  };
  const upload = async (list: FileList | null) => {
    const got = [...(list ?? [])];
    if (pick.current) pick.current.value = "";
    if (!got.length) return;
    const good = got.filter((f) => KIND.test(f.name) && f.size <= 200_000);
    const next = { ...draft };
    for (const f of good) {
      // A file from the disk has no folder: it replaces the one file of that name, if there is exactly one.
      const same = Object.keys(next).filter((n) => n.split("/").at(-1) === f.name);
      next[same.length === 1 ? same[0] : f.name] = await f.text();
    }
    setDraft(next);
    const left = got.length - good.length;
    setSay(`${good.length} read.${left ? ` ${left} left out: only .yaml, .yml, .tf and .csv up to 200 KB.` : ""}`);
  };

  return (
    <section id="files">
      <h2>The files, and yours</h2>
      <p className="lead">Edit them here, or clear them and bring your own: Deployments with <code>DB_HOST</code>, <code>DB_POOL_SIZE</code> and{" "}
        <code>WORKERS</code>, their autoscalers, CronJobs, the Cloud SQL resource, a <code>profile.yaml</code> and a traffic export. Files are
        checked and not kept. Leave secrets out.</p>
      <div className="card">
        <div className="row">
          <label className="grow">File <select value={here} onChange={(e) => setOpen(e.target.value)}>
            {names.map((n) => <option key={n} value={n}>{n}{work.base && draft[n] !== work.base[n] ? " (changed)" : ""}</option>)}
          </select></label>
          <button disabled={!here} onClick={() => { const { [here]: _, ...rest } = draft; setDraft(rest); setOpen(""); }}>Remove this file</button>
        </div>
        <textarea rows={18} spellCheck={false} aria-label={here || "No file"} disabled={!here} value={draft[here] ?? ""}
          onChange={(e) => setDraft({ ...draft, [here]: e.target.value })} />
        <div className="row">
          <button className="primary" disabled={busy || !dirty} onClick={() => replace(draft)}>Check these files</button>
          <button disabled={busy || !dirty} onClick={() => { setDraft(work.files); setSay(""); }}>Discard edits</button>
          <span aria-live="polite">{say || (dirty ? "Edited, not checked yet." : "")}</span>
        </div>
        <div className="row">
          <label className="grow">New file <input value={name} placeholder="apps/my-api/deployment.yaml" onChange={(e) => setName(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && add()} /></label>
          <button onClick={add}>Add file</button>
          <button onClick={() => pick.current?.click()}>Upload files</button>
          <input ref={pick} type="file" multiple hidden accept=".yaml,.yml,.tf,.csv" onChange={(e) => void upload(e.target.files)} />
          <button disabled={busy} onClick={() => replace({}, null)}>Clear all files</button>
          <button disabled={busy || dirty} onClick={() => replace(work.files, work.files)}>Use as the main branch</button>
        </div>
      </div>
    </section>
  );
}
