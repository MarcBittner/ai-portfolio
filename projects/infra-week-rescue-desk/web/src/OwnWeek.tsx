import { useEffect, useState } from "react";
import { readTables } from "./api";
import type { Sample, State } from "./types";

const HELP = [
  ["Jobs", "\"where\" is desk or window. \"date set by\" is directive, audit or own. Leave \"due\" empty for a job without a date. \"after\" and \"not with\" name other jobs, with ; between them."],
  ["People", "Hours are what is left on that day after meetings. \"windows\" is how many maintenance windows the person agreed to this week."],
  ["Windows", "One window a day at most. \"systems\" names the systems that may go down in it, or any."],
];

export function OwnWeek({ sample, tables, change, show }: { sample: Sample; tables: State["tables"]; change: (s: Partial<State>) => void; show: () => void }) {
  const start = tables ?? [sample.jobs, sample.people, sample.windows];
  const [text, setText] = useState(start as [string, string, string]);
  const [note, setNote] = useState<{ bad: boolean; text: string }>();
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (!tables) { setText([sample.jobs, sample.people, sample.windows]); setNote(undefined); } }, [tables, sample]);
  const go = async () => {
    setBusy(true);
    try {
      const week = await readTables(text);
      change({ week, tables: text, events: [], steps: [] });
      setNote({ bad: false, text: `Read ${week.jobs.length} jobs, ${week.people.length} people and ${week.windows.length} windows. Your answer is at the top of the page.` });
      show();
    } catch (e) {
      setNote({ bad: true, text: (e as Error).message });
    }
    setBusy(false);
  };
  return (
    <details>
      <summary>Plan your own week</summary>
      <p>Change the three tables or paste your own from a spreadsheet, with the heads as they are. Up to 40 jobs, 12 people and 6 windows.</p>
      {HELP.map(([name, help], i) => (
        <label key={name} className="table"><b>{name}</b> <span>{help}</span>
          <textarea rows={i === 0 ? 10 : 7} wrap="off" spellCheck={false} value={text[i]} onChange={(e) => setText(text.map((t, k) => (k === i ? e.target.value : t)) as [string, string, string])} />
        </label>
      ))}
      <button disabled={busy} onClick={go}>Plan my week</button>
      {note && <p role="status" className={note.bad ? "error" : "ok"}>{note.text}</p>}
    </details>
  );
}
