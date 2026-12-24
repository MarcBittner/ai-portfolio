import { useState } from "react";
import { now, parseWhen, stamp, wall } from "./lib/dates";
import { decode } from "./lib/decode";
import { acceptShort, loadFile, type Desk, type Reach, type Report } from "./lib/desk";
import { sha256 } from "./lib/sha256";
import { ACCOUNTS, recognise, SYSTEM, SYSTEMS, table, type ExportFile, type SystemId } from "./lib/systems";

type Props = { desk: Desk; report: Report; change: (d: Desk, note?: string) => void; startOwn: () => void };
const MAX = 10 * 1024 * 1024;
const message = (e: unknown) => (e instanceof Error ? e.message : String(e));

/** In the sample company an edited file is also the new truth, or the next export would undo the edit. */
const put = (d: Desk, id: SystemId, f: ExportFile): Desk => {
  const next = loadFile(d, id, f);
  return next.tenant ? { ...next, tenant: { ...next.tenant, files: { ...next.tenant.files, [id]: f.text } } } : next;
};

export function Exports({ desk, report, change, startOwn }: Props) {
  const [errors, setErrors] = useState<string[]>([]);
  const [editing, setEditing] = useState<SystemId>();

  async function load(list: FileList | null) {
    const failed: string[] = [], done: string[] = [];
    const read: { id: SystemId; file: ExportFile }[] = [];
    for (const f of Array.from(list ?? [])) {
      try {
        if (f.size > MAX) throw new Error("larger than 10 MB.");
        const bytes = new Uint8Array(await f.arrayBuffer()), text = decode(bytes);
        const id = recognise(text);
        read.push({ id, file: { name: f.name, text, takenAt: Math.min(wall(f.lastModified), now()), sha256: sha256(bytes) } });
      } catch (e) { failed.push(`${f.name}: ${message(e)}`); }
    }
    let next = desk;
    // The staff list goes first, because every other file is matched against it.
    for (const { id, file } of read.sort((a, b) => Number(b.id === "hr") - Number(a.id === "hr"))) {
      try { next = put(next, id, file); done.push(SYSTEM[id].name); } catch (e) { failed.push(`${file.name}: ${message(e)}`); }
    }
    setErrors(failed);
    if (done.length) change(next, `Loaded: ${done.join(", ")}. Check the time each one was taken.`);
  }

  const reach: [Reach, string][] = [...ACCOUNTS.map((a) => [a, SYSTEM[a].name] as [Reach, string]), ["devices", "Devices"]];
  return (
    <section className="exports">
      <h2>Exports</h2>
      <p>A removal counts as proven only when an export taken after it shows it. Load CSV files as the admin tools write them; the desk tells them apart by their columns.</p>
      <div className="buttons">
        <label className="file main">Load export files<input type="file" multiple accept=".csv,.txt,.tsv,text/csv" onChange={(e) => { const input = e.target; void load(input.files).then(() => { input.value = ""; }); }} /></label>
        {desk.mode === "sample" && <button onClick={startOwn}>Start empty with my own files</button>}
      </div>
      {errors.map((e) => <p key={e} className="error" role="alert">{e}</p>)}
      <div className="scroll"><table>
        <thead><tr><th>System</th><th>File</th><th>Taken</th><th>Rows</th><th></th></tr></thead>
        <tbody>{SYSTEMS.map((s) => {
          const f = desk.files[s.id], short = report.partial[s.id];
          return (
            <tr key={s.id}>
              <td>{s.name}<small>{s.source}</small></td>
              <td>{f ? f.name : "Not loaded, not checked"}
                {short && <div className="error">{short.missing} of {short.of} accounts of current staff are missing. A missing row in this file is not proof. <button className="small" onClick={() => change(acceptShort(desk, s.id), `${s.name}: this export now counts as complete.`)}>They were really deleted</button></div>}</td>
              <td>{f && <input type="datetime-local" aria-label={`${s.name} taken`} value={stamp(f.takenAt)} onChange={(e) => { const t = parseWhen(e.target.value); if (t !== null) change(loadFile(desk, s.id, { ...f, takenAt: t })); }} />}</td>
              <td>{f ? table(s.id, f).rows.length : ""}</td>
              <td><button onClick={() => setEditing(editing === s.id ? undefined : s.id)}>{f ? "Edit" : "Paste"}</button></td>
            </tr>
          );
        })}</tbody>
      </table></div>
      {editing && <Editor key={editing} id={editing} desk={desk} change={change} close={() => setEditing(undefined)} />}
      <fieldset><legend>Main sign-in</legend>
        <label>Single sign-on goes through <select value={desk.idp} onChange={(e) => change({ ...desk, idp: e.target.value as Desk["idp"] })}><option value="entra">Microsoft Entra ID</option><option value="google">Google Workspace</option></select></label>
      </fieldset>
      <fieldset><legend>Reaches member records</legend>
        {reach.map(([id, name]) => <label key={id} className="check"><input type="checkbox" checked={desk.reach[id]} onChange={(e) => change({ ...desk, reach: { ...desk.reach, [id]: e.target.checked } })} /> {name}</label>)}
      </fieldset>
    </section>
  );
}

function Editor({ id, desk, change, close }: { id: SystemId; desk: Desk; change: Props["change"]; close: () => void }) {
  const f = desk.files[id], s = SYSTEM[id];
  const [text, setText] = useState(f?.text ?? s.needs.join(",") + "\n");
  const [error, setError] = useState("");
  const apply = () => {
    try {
      change(put(desk, id, { name: f?.name ?? `${id}.csv`, text, takenAt: f?.takenAt ?? now() }), `${s.name} is updated.`);
      close();
    } catch (e) { setError(message(e)); }
  };
  return (
    <div className="editor">
      <h3>{s.name}</h3>
      <p>Needs these columns: {s.needs.join(", ")}. Others are ignored.</p>
      <textarea aria-label={`${s.name} as CSV`} value={text} onChange={(e) => setText(e.target.value)} spellCheck={false} wrap="off" rows={14} />
      {error && <p className="error" role="alert">{error}</p>}
      <div className="buttons"><button className="main" onClick={apply}>Apply</button><button onClick={close}>Cancel</button></div>
    </div>
  );
}
