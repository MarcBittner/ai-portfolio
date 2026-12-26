import { useMemo, useState } from "react";
import { type Judged, type Quarter, best, options, worth } from "./plan";
import { readQuarter } from "./tables";
import { type State, FRESH, boardNote, money } from "./view";

export function Worth({ q, plan }: { q: Quarter; plan: string[] }) {
  const rows = useMemo(() => worth(q, plan), [q, plan]);
  if (!rows.length) return null;
  return (
    <section>
      <h2>Why this platform work, and not just the cheapest piece</h2>
      <p>A piece can do nothing alone and still be needed, because the slowest step moves once the first one is fixed.</p>
      <div className="scroll"><table>
        <thead><tr><th>Work</th><th>Alone it saves</th><th>Without it, the best plan breaks on</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.item.id}><th>{r.item.name}</th><td>{r.alone === 0 ? "no day" : r.alone === 1 ? "1 day" : `${r.alone} days`}</td>
            <td>{!r.inPlan ? "not in the best plan" : r.without.length ? r.without.join("; ") : "no day"}</td></tr>
        ))}</tbody>
      </table></div>
    </section>
  );
}

export function Extra({ q }: { q: Quarter }) {
  const all = useMemo(() => options(q), [q]);
  const name = (id: string) => q.items.find((i) => i.id === id)!.name;
  return (
    <section>
      <h2>One more person: what it brings back this quarter</h2>
      <p>The best plan was worked out again with each. A contractor gives {q.contractorWeeks} weeks of work this quarter, a new hire {q.hireWeeks}.</p>
      <div className="scroll"><table className="wide">
        <thead><tr><th>Person</th><th>Cost</th><th>Comes in</th><th>Goes out</th><th>Revenue less cost of the work</th><th>Left after paying the person</th></tr></thead>
        <tbody>{all.map((o) => (
          <tr key={o.kind + o.skill}><th>{o.skill === "qa" ? "QA" : o.skill} {o.kind === "hire" ? "hire" : "contractor"}{o.fixes > 0 && <em>saves {o.fixes} {o.fixes === 1 ? "day" : "days"}</em>}{o.signed > 0 && <em>keeps a signed contract</em>}</th>
            <td data-l="Cost">{money(o.cost)}</td><td data-l="Comes in">{o.brings.map(name).join(", ") || "nothing"}</td><td data-l="Goes out">{o.drops.map(name).join(", ") || "nothing"}</td>
            <td data-l="Revenue less cost of the work">{signed(o.gain)}</td><td data-l="Left after paying the person" className={o.net > 0 ? "ok" : ""}>{signed(o.net)}</td></tr>
        ))}</tbody>
      </table></div>
      <p className="hint">A hire stays after this quarter. This table counts neither the later work nor the later pay.</p>
    </section>
  );
}

const signed = (n: number) => (n > 0 ? `+${money(n)}` : n < 0 ? `−${money(-n)}` : "$0");

export function Note({ q, chosen, now, plan, goal }: { q: Quarter; chosen: string[]; now: Judged; plan: string[]; goal: Judged }) {
  const [open, setOpen] = useState(false);
  const [say, setSay] = useState("");
  const text = useMemo(() => (open ? boardNote(q, chosen, now, plan, goal, options(q)[0]) : ""), [open, q, chosen, now, plan, goal]);
  const copy = () => {
    const failed = () => setSay("Select the text to copy it.");
    if (!navigator.clipboard) return failed();
    navigator.clipboard.writeText(text).then(() => setSay("Copied."), failed);
  };
  return (
    <section>
      <h2>What to tell the board</h2>
      <button aria-expanded={open} onClick={() => { setOpen(!open); setSay(""); }}>{open ? "Close the note" : "Write the board note"}</button>
      {open && <><pre>{text}</pre><button className="plain" onClick={copy}>Copy the text</button> <span role="status">{say}</span></>}
    </section>
  );
}

const HELP = [
  ["Settings", "Speeds are what your platform reaches today. Amounts are in thousands of dollars."],
  ["Work", "Weeks per skill. \"effect\" says what platform work changes: lookup, sms, push, voice or secondRate with a number per second, and lane, second, watch or spare with 1. Up to 16 rows, 8 of them with an effect."],
  ["Team", "Weeks each person is here this quarter. Skills: backend, cloud, mobile, qa."],
];

export function OwnTables({ state, change }: { state: State; change: (s: Partial<State>) => void }) {
  const [text, setText] = useState(state.tables);
  const [note, setNote] = useState<{ bad: boolean; text: string }>();
  const go = () => {
    try {
      const q = readQuarter(...text);
      // The features first, as Sales would ask; the reader sees what that does.
      change({ tables: text, own: true, bigger: null, gone: [], chosen: best({ ...q, support: state.support, days: [] }), day: FRESH.day });
      setNote({ bad: false, text: `Read ${q.items.length} pieces of work and ${q.team.length} people. The page above now shows the plan with the signed contracts and the most revenue. Press "Use the best plan" to put the alerts first.` });
    } catch (e) {
      setNote({ bad: true, text: (e as Error).message });
    }
  };
  return (
    <details className="own">
      <summary>Plan your own quarter</summary>
      <p>Change the three tables or paste your own from a spreadsheet, with the heads as they are.</p>
      {HELP.map(([name, help], i) => (
        <label key={name} className="table"><b>{name}</b> <span>{help}</span>
          <textarea rows={i === 2 ? 8 : 12} wrap="off" spellCheck={false} value={text[i]} onChange={(e) => setText(text.map((t, k) => (k === i ? e.target.value : t)) as State["tables"])} /></label>
      ))}
      <button onClick={go}>Plan this quarter</button>
      {note && <p role="status" className={note.bad ? "error" : "fine"}>{note.text}</p>}
    </details>
  );
}
