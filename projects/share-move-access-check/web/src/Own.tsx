import { useState } from "react";
import { call, type Inputs, type Report } from "./model";

const PARTS: { id: keyof Inputs; name: string; how: string; rows: number }[] = [
  { id: "icacls", name: "Folder permissions", how: "The output of: icacls S:\\Share /t. Run it as an administrator on a Windows set to English.", rows: 14 },
  { id: "groups", name: "Groups", how: "Columns group, where, member. One row for each member. A member can be a group. Where is \"domain\", or the server for a local group.", rows: 7 },
  { id: "people", name: "People", how: "Columns login, name, active (yes or no), new_login. A role column is optional.", rows: 7 },
  { id: "shares", name: "Share permissions", how: "Columns folder, who, right (Read, Change or Full Control). Get-SmbShareAccess lists them.", rows: 4 },
  { id: "files", name: "Files to ask about", how: "Columns file, label, text. The first line is enough if you only check access.", rows: 6 },
];

export function Own({ inputs, onUse }: { inputs: Inputs; onUse: (i: Inputs) => void }) {
  const [text, setText] = useState(inputs);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const put = (id: keyof Inputs, value: string) => { setText((t) => ({ ...t, [id]: value })); setError(""); };
  const check = () => {
    setBusy(true);
    call<Report>("check", { inputs: text }).then(() => onUse(text)).catch((e: Error) => { setError(e.message); setBusy(false); });
  };
  return (
    <section className="own"><h2>Check your own share</h2>
      <p>The boxes hold the share you see now. Change a line, or put in what your server prints. Use test names if you are not allowed to share the real ones.</p>
      {PARTS.map((p) => (
        <div className="part" key={p.id}>
          <label htmlFor={p.id}><b>{p.name}</b><small>{p.how}</small></label>
          <textarea id={p.id} spellCheck={false} wrap="off" rows={p.rows} value={text[p.id]} onChange={(e) => put(p.id, e.target.value)} />
          <label className="file">Load a file<input type="file" accept=".txt,.csv" onChange={async (e) => {
            const f = e.target.files?.[0]; e.target.value = "";
            if (!f) return;
            const b = new Uint8Array(await f.arrayBuffer());
            // Windows PowerShell 5 writes redirected output as UTF-16.
            put(p.id, new TextDecoder(b[0] === 0xff && b[1] === 0xfe ? "utf-16le" : "utf-8").decode(b));
          }} /></label>
        </div>
      ))}
      {error && <p className="error" role="alert">{error}</p>}
      <button className="main" disabled={busy} onClick={check}>Check this share</button>
    </section>
  );
}
