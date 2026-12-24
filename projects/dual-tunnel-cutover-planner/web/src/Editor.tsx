import { useEffect, useState } from "react";
import type { Change, Device, Layer, Package } from "./types";

const BLANK = { name: "", site: "", layer: "outer" as Layer, hub: false, config: "" };

export function Editor({ pkg, busy, onCheck, onDirty }: { pkg: Package; busy: boolean; onCheck: (p: Package) => void; onDirty: (d: boolean) => void }) {
  const [draft, setDraft] = useState(pkg);
  const [name, setName] = useState(pkg.devices[0]?.name ?? "");
  const [fresh, setFresh] = useState(BLANK);
  useEffect(() => {
    setDraft(pkg);
    setName((n) => (pkg.devices.some((d) => d.name === n) ? n : pkg.devices[0]?.name ?? ""));
  }, [pkg.devices, pkg.changes]); // a new rule keeps both lists, and with them the reader's edits

  const device = draft.devices.find((d) => d.name === name);
  const mine = draft.changes.filter((c) => c.device === name);
  const dirty = draft.devices !== pkg.devices || draft.changes !== pkg.changes;
  useEffect(() => onDirty(dirty));
  const edit = (patch: Partial<Device>) => setDraft({ ...draft, devices: draft.devices.map((d) => (d.name === name ? { ...d, ...patch } : d)) });
  const editChange = (id: string, text: string) => setDraft({ ...draft, changes: draft.changes.map((c) => (c.id === id ? { ...c, text } : c)) });
  const addChange = () => {
    const n = Math.max(0, ...draft.changes.map((c) => Number(/^C(\d+)/.exec(c.id)?.[1] ?? 0))) + 1;
    const c: Change = { id: `C${String(n).padStart(2, "0")}`, device: name, title: "", part: null, text: "" };
    setDraft({ ...draft, changes: [...draft.changes, c] });
  };
  const remove = () => {
    const devices = draft.devices.filter((d) => d.name !== name);
    setDraft({ ...draft, devices, changes: draft.changes.filter((c) => c.device !== name) });
    setName(devices[0]?.name ?? "");
  };
  const add = () => {
    setDraft({ ...draft, devices: [...draft.devices, { ...fresh, name: fresh.name.trim(), site: fresh.site.trim() }] });
    setName(fresh.name.trim());
    setFresh(BLANK);
  };
  const read = async (f?: File) => {
    if (!f) return;
    const config = await f.text();
    const host = /^\s*(?:hostname|set system host-name)\s+(\S+)/m.exec(config)?.[1] ?? f.name.replace(/\.\w+$/, "");
    setFresh((x) => ({ ...x, config, name: x.name || host }));
  };
  const taken = draft.devices.some((d) => d.name === fresh.name.trim());

  return (
    <section aria-labelledby="h-pkg">
      <h2 id="h-pkg">The package: configs and changes</h2>
      <p className="note"><b>This page is public.</b> Paste lab or sanitised configs only. The text is checked in memory and not stored. Cisco IOS XE and Junos (set lines or braces) are read.</p>
      <div className="row fields">
        <label>Gateway
          <select value={name} onChange={(e) => setName(e.target.value)}>
            {draft.devices.map((d) => <option key={d.name}>{d.name}</option>)}
          </select>
        </label>
        {device && <>
          <label>Site<input value={device.site} onChange={(e) => edit({ site: e.target.value })} /></label>
          <label>Layer<select value={device.layer} onChange={(e) => edit({ layer: e.target.value as Layer })}><option>outer</option><option>inner</option></select></label>
          <label className="check"><input type="checkbox" checked={device.hub} onChange={(e) => edit({ hub: e.target.checked })} /> Hub</label>
          <button onClick={remove}>Remove gateway</button>
        </>}
      </div>
      {device && (
        <div className="two">
          <label>Running config<textarea spellCheck={false} rows={18} value={device.config} onChange={(e) => edit({ config: e.target.value })} /></label>
          <div>
            {mine.map((c) => (
              <label key={c.id}>Change {c.id}{c.title && `: ${c.title}`}
                <textarea spellCheck={false} rows={mine.length > 1 ? 8 : 16} value={c.text} onChange={(e) => editChange(c.id, e.target.value)} />
              </label>
            ))}
            {!mine.length && <p className="note">No change for this gateway.</p>}
            <button onClick={addChange}>Add a change</button>
          </div>
        </div>
      )}
      <details>
        <summary>Use your own gateways</summary>
        <div className="row fields">
          <button onClick={() => { setDraft({ ...draft, devices: [], changes: [] }); setName(""); }}>Empty the package</button>
          <label>Config file<input type="file" accept=".cfg,.conf,.txt" onChange={(e) => { void read(e.target.files?.[0]); e.target.value = ""; }} /></label>
          <label>Name<input value={fresh.name} onChange={(e) => setFresh({ ...fresh, name: e.target.value })} /></label>
          <label>Site<input value={fresh.site} onChange={(e) => setFresh({ ...fresh, site: e.target.value })} /></label>
          <label>Layer<select value={fresh.layer} onChange={(e) => setFresh({ ...fresh, layer: e.target.value as Layer })}><option>outer</option><option>inner</option></select></label>
          <label className="check"><input type="checkbox" checked={fresh.hub} onChange={(e) => setFresh({ ...fresh, hub: e.target.checked })} /> Hub</label>
        </div>
        <label>Config<textarea spellCheck={false} rows={6} value={fresh.config} onChange={(e) => setFresh({ ...fresh, config: e.target.value })} /></label>
        <button disabled={!fresh.name.trim() || !fresh.site.trim() || !fresh.config.trim() || taken} onClick={add}>Add gateway</button>
        {taken && <span className="note"> That name is already in the package.</span>}
      </details>
      <div className="row check-row">
        <button className="primary" disabled={busy || !dirty || !draft.devices.length || !draft.changes.length} onClick={() => onCheck({ ...pkg, devices: draft.devices, changes: draft.changes, run: null })}>Check my edits</button>
        <span className="note">{!draft.devices.length ? "Add at least one gateway." : !draft.changes.length ? "Add at least one change." : dirty ? "Your edits are not checked yet." : "Edit a config or a change, then check it here."}</span>
      </div>
    </section>
  );
}
