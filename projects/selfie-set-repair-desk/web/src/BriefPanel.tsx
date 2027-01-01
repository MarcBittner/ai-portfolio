import { useState } from "react";
import { BRIEF, briefProblem, type Brief } from "./rules";

type Num = { [K in keyof Brief]: Brief[K] extends number ? K : never }[keyof Brief];
const FIELDS: [Num, string][] = [
  ["recentMin", "Selfies of today, least"], ["recentMax", "Selfies of today, most"], ["poseMin", "Head turns, least"], ["poseMax", "Head turns, most"],
  ["oldMin", "Old photos, least"], ["oldMax", "Old photos, most"], ["gapMonths", "Months between oldest and newest"], ["yearsBack", "Years back"],
  ["minAge", "Youngest age in a photo"], ["turn", "Smallest head turn, degrees"], ["minSide", "Shortest side, pixels"],
  ["centsEach", "Cents for each photo"], ["bonusPct", "Bonus, percent"],
];

export default function BriefPanel({ brief, change, note }: { brief: Brief; change: (b: Brief) => void; note: string }) {
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [problem, setProblem] = useState<string | null>(null);
  const edit = (key: Num | "deadline", text: string) => {
    const typed = { ...draft, [key]: text };
    setDraft(typed);
    const next = { ...brief } as Record<string, unknown>;
    for (const [k, t] of Object.entries(typed)) next[k] = k === "deadline" ? t : t.trim() === "" ? NaN : Number(t);
    const bad = briefProblem(next as unknown as Brief);
    setProblem(bad);
    if (!bad) { change(next as unknown as Brief); setDraft({}); }
  };
  const standard = JSON.stringify(brief) === JSON.stringify(BRIEF);
  return (
    <section className="brief" aria-label="Project brief">
      <h2>Project brief</h2>
      <p>Change a rule and the sets are judged again.</p>
      <label className="check"><input type="checkbox" checked={brief.chatCopies} onChange={(e) => change({ ...brief, chatCopies: e.target.checked })} /> Accept chat-app copies as old photos</label>
      {note && <p className="note" role="status">{note}</p>}
      <details>
        <summary>All rules</summary>
        <div className="fields">
          {FIELDS.map(([k, label]) => (
            <label key={k}><span>{label}</span><input inputMode="numeric" maxLength={6} value={draft[k] ?? String(brief[k])} onChange={(e) => edit(k, e.target.value)} /></label>
          ))}
          <label><span>Bonus for sets complete before (00:00 UTC)</span><input type="date" value={draft.deadline ?? brief.deadline} onChange={(e) => edit("deadline", e.target.value)} /></label>
        </div>
      </details>
      {problem && <p className="bad" role="alert">{problem} The last valid brief still applies.</p>}
      {(!standard || problem) && <button type="button" onClick={() => { setDraft({}); setProblem(null); change({ ...BRIEF }); }}>Back to the standard brief</button>}
    </section>
  );
}
