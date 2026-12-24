import { type ChangeEvent, useEffect, useState } from "react";
import type { Tables } from "./api";

const PARTS = [
  { key: "people", name: "People", help: "Skills and colleges they know, split by semicolons, and hours for client work in each week. A rate marks outside help." },
  { key: "colleges", name: "Colleges", help: "What the contract covers, hours left, notice to move a date, handover hours, and working days until a new person has an account." },
  { key: "work", name: "Work", help: "“set by” is incident, law, contract or us. “can move to” is the latest date the contract allows. “not by” names who made the fix, so someone else checks it." },
] as const;

export function OwnNumbers({ tables, busy, problems, onPlan }: {
  tables: Tables; busy: boolean; problems: string[]; onPlan: (next: Tables) => void;
}) {
  const [draft, setDraft] = useState(tables);
  useEffect(() => setDraft(tables), [tables]);
  const load = (key: keyof Tables) => async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (file) { const text = await file.text(); setDraft((d) => ({ ...d, [key]: text })); }
  };
  return (
    <section aria-labelledby="own">
      <h2 id="own">Use your own numbers</h2>
      <p className="lead">Paste from a spreadsheet, load a CSV file, or edit here. The server keeps nothing.</p>
      <label className="start">Week starts on Monday
        <input type="date" value={draft.starts_on} onChange={(e) => setDraft({ ...draft, starts_on: e.target.value })} /></label>
      {PARTS.map((p) => (
        <div className="part" key={p.key}>
          <label htmlFor={`t-${p.key}`}>{p.name}</label> <small>{p.help}</small>
          <textarea id={`t-${p.key}`} spellCheck={false} wrap="off" rows={p.key === "work" ? 12 : 8} value={draft[p.key]}
            onChange={(e) => setDraft({ ...draft, [p.key]: e.target.value })} />
          <label className="file">Load {p.name.toLowerCase()} file <input type="file" accept=".csv,.tsv,.txt" onChange={load(p.key)} /></label>
        </div>
      ))}
      {problems.length > 0 && <ul className="problem" role="alert">{problems.map((p) => <li key={p}>{p}</li>)}</ul>}
      <button className="main" disabled={busy} onClick={() => onPlan(draft)}>Plan these numbers</button>
    </section>
  );
}
