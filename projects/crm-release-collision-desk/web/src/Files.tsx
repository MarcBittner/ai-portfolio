import { useRef, useState } from "react";
import type { Change, Workspace } from "./types";
import { placeFor } from "./view";

type Scope = "org" | "data" | string;
const DATA = { records: "renewals.csv", events: "events.csv" } as const;

export function Files({ ws, edit, notChecked }: { ws: Workspace; edit: (c: Partial<Workspace>) => void; notChecked: { file: string }[] }) {
  const [scope, setScope] = useState<Scope>("org");
  const [path, setPath] = useState("");
  const [said, setSaid] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const change = ws.changes.find((c) => c.id === scope);
  const where: Scope = scope === "data" || change ? scope : "org";
  const files: Record<string, string> = where === "data" ? { [DATA.records]: ws.records, [DATA.events]: ws.events } : change ? change.files : ws.org;
  const names = Object.keys(files).sort(), current = names.includes(path) ? path : names[0];
  const put = (next: Record<string, string>) => {
    if (where === "data") edit({ records: next[DATA.records], events: next[DATA.events] });
    else if (change) setChange({ files: next });
    else edit({ org: next });
  };
  const setChange = (c: Partial<Change>) => edit({ changes: ws.changes.map((x) => (x.id === change!.id ? { ...x, ...c } : x)) });
  const load = async (list: FileList | null) => {
    if (!list?.length) return;
    const next = { ...files }, bad: string[] = [];
    for (const f of [...list].slice(0, 100)) {
      if (f.size > 200_000 || !(where === "data" ? /\.csv$/i : /(-meta\.xml|\.json|\.tmdl)$/i).test(f.name)) bad.push(f.name);
      else if (where === "data") next[/event/i.test(f.name) ? DATA.events : DATA.records] = await f.text();
      else next[placeFor(f.name, ws)] = await f.text();
    }
    put(next);
    setSaid(bad.length ? `Not taken: ${bad.join(", ")}. This page reads ${where === "data" ? ".csv" : "-meta.xml, .json and .tmdl"} files up to 200 KB.` : `${list.length} added.`);
  };
  return (
    <section className="card files">
      <h2>The files behind it, or your own</h2>
      <p>Edit a file and the result above changes. Or add your own: Salesforce source files, Power Automate definitions (<code>.json</code>) and Power BI tables (<code>.tmdl</code>). The server works on them and keeps no copy.</p>
      <div className="row">
        <label>Show <select value={where} onChange={(e) => { setScope(e.target.value); setSaid(""); }}>
          <option value="org">In production today</option>
          {ws.changes.map((c) => <option key={c.id} value={c.id}>{c.id}: {c.title}</option>)}
          <option value="data">Renewals and next week's events</option>
        </select></label>
        {names.length > 0 && <label>File <select value={current} onChange={(e) => setPath(e.target.value)}>{names.map((n) => <option key={n} value={n}>{n}{notChecked.some((x) => x.file === n) ? " (not checked)" : ""}</option>)}</select></label>}
      </div>
      {current ? <textarea spellCheck={false} rows={16} value={files[current]} aria-label={current} onChange={(e) => put({ ...files, [current]: e.target.value })} /> : <p className="quietline">{change?.deletes.length ? "This change adds no file." : "No files yet."}</p>}
      <div className="row">
        <button onClick={() => input.current?.click()}>Add or replace files</button>
        <input ref={input} type="file" multiple hidden aria-label="Files to add" onChange={(e) => { void load(e.target.files); e.target.value = ""; }} />
        {current && where !== "data" && <button className="link" onClick={() => { const { [current]: _, ...rest } = files; put(rest); }}>Remove this file here</button>}
        <span role="status">{said}</span>
      </div>
      {change && <Extras ws={ws} change={change} set={setChange} />}
    </section>
  );
}

function Extras({ ws, change, set }: { ws: Workspace; change: Change; set: (c: Partial<Change>) => void }) {
  const [r, setR] = useState({ field: "", from: "", to: "" });
  const [gone, setGone] = useState("");
  return (
    <div className="extras">
      <label>Title <input value={change.title} maxLength={200} onChange={(e) => set({ title: e.target.value })} /></label>
      <label>Done by <select value={change.owner} onChange={(e) => set({ owner: e.target.value })}>{Object.keys(ws.admins).map((a) => <option key={a}>{a}</option>)}</select></label>
      <div>
        <h3>Deletes from production</h3>
        {change.deletes.map((d) => <p key={d}><code>{d}</code> <button className="link" onClick={() => set({ deletes: change.deletes.filter((x) => x !== d) })}>Take back</button></p>)}
        <div className="row"><select aria-label="File to delete" value={gone} onChange={(e) => setGone(e.target.value)}><option value="">Choose a file</option>{Object.keys(ws.org).sort().filter((p) => !change.deletes.includes(p)).map((p) => <option key={p}>{p}</option>)}</select>
          <button disabled={!gone} onClick={() => { set({ deletes: [...change.deletes, gone] }); setGone(""); }}>Delete it in this change</button></div>
      </div>
      <div>
        <h3>Replaces a picklist value on all records</h3>
        {change.replaces.map((x, i) => <p key={i}>{x.field}: {x.from} becomes {x.to} <button className="link" onClick={() => set({ replaces: change.replaces.filter((_, n) => n !== i) })}>Take back</button></p>)}
        <div className="row">
          <input placeholder="Field, such as Stage__c" aria-label="Field" maxLength={80} value={r.field} onChange={(e) => setR({ ...r, field: e.target.value })} />
          <input placeholder="Old value" aria-label="Old value" maxLength={200} value={r.from} onChange={(e) => setR({ ...r, from: e.target.value })} />
          <input placeholder="New value" aria-label="New value" maxLength={200} value={r.to} onChange={(e) => setR({ ...r, to: e.target.value })} />
          <button disabled={!r.field || !r.from || !r.to} onClick={() => { set({ replaces: [...change.replaces, r] }); setR({ field: "", from: "", to: "" }); }}>Add</button>
        </div>
      </div>
    </div>
  );
}
