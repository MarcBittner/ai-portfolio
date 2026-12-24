import { useEffect, useState } from "react";
import * as api from "./api";
import type { Shared } from "./App";
import type { State, Tables } from "./types";

const parts: { key: Exclude<keyof Tables, "graceDays" | "packageRule">; label: string; hint: string }[] = [
  { key: "log", label: "Reading log", hint: "Answer is what the site did, open or refused. Network is who owns the address. Leave it empty if you do not know." },
  { key: "customers", label: "Libraries", hint: "Networks are the owner names that belong to the library, split by semicolons." },
  { key: "agreements", label: "Signed agreements", hint: "Product is a collection or a single title." },
  { key: "accessRows", label: "Access rows on the site", hint: "What the delivery site works with. Agreement links a row to what was signed." },
  { key: "ranges", label: "Address ranges", hint: "Blocks, single addresses, 198.18.64.* or from - to." },
  { key: "collections", label: "Collections", hint: "Leave \"to\" empty while the title is still in the collection." },
  { key: "titles", label: "Titles", hint: "" },
];

export function DataScreen({ fail, calm, done }: Shared & { done: (s: State) => void }) {
  const [t, setT] = useState<Tables>();
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.tables().then(setT, fail); }, [fail]);
  if (!t) return <p>Loading the tables.</p>;
  const use = async () => {
    calm();
    setBusy(true);
    try { done(await api.useTables(t)); } catch (e) { fail(e); window.scrollTo({ top: 0, behavior: "smooth" }); } finally { setBusy(false); }
  };
  return (
    <>
      <h1>Try it with your own tables</h1>
      <p className="lead">These are the tables behind the desk now. Edit them, or paste your own from a spreadsheet with the same first line. Do not paste real reader data into a public demo.</p>
      <div className="form">
        <label>Grace period in days, for every library <input type="number" min={0} max={120} value={t.graceDays} onChange={(e) => setT({ ...t, graceDays: Math.trunc(Number(e.target.value)) })} /></label>
        <label>Paid years are judged by <select value={t.packageRule} onChange={(e) => setT({ ...t, packageRule: e.target.value as Tables["packageRule"] })}>
          <option value="Today">what the collection holds today</option><option value="IssueDate">what it held when the issue came out</option></select></label>
      </div>
      {parts.map((p) => (
        <label key={p.key} className="table">{p.label} <span className="soft">{p.hint}</span>
          <textarea rows={7} wrap="off" spellCheck={false} value={t[p.key]} onChange={(e) => setT({ ...t, [p.key]: e.target.value })} />
        </label>
      ))}
      <button className="main" disabled={busy} onClick={use}>Check and use these tables</button>
    </>
  );
}
