import { useState } from "react";
import { DISCIPLINES, type Discipline, type Item, type Task } from "./types";

/** Keeps half-typed values in the field, and passes on only what the plan can hold. */
export function Num({ value, min, max, label, onChange }: {
  value: number; min: number; max: number; label: string; onChange: (n: number) => void;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  return (
    <input type="number" min={min} max={max} aria-label={label} value={draft ?? value}
      onChange={(e) => {
        const n = Number(e.target.value);
        setDraft(e.target.value);
        if (e.target.value !== "" && Number.isInteger(n) && n >= min && n <= max) onChange(n);
      }}
      onBlur={() => setDraft(null)} />
  );
}

export function Words({ value, label, max = 160, onChange, required = true }: {
  value: string; label: string; max?: number; required?: boolean; onChange: (s: string) => void;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  return (
    <input value={draft ?? value} maxLength={max} aria-label={label}
      onChange={(e) => setDraft(e.target.value)}
      onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
      onBlur={() => {
        const text = draft?.trim();
        if (text !== undefined && text !== value && (text || !required)) onChange(text);
        setDraft(null);
      }} />
  );
}

export function RequestForm({ item, onChange }: { item: Item; onChange: (i: Item) => void }) {
  const task = (id: string, change: Partial<Task>) =>
    onChange({ ...item, tasks: item.tasks.map((t) => (t.id === id ? { ...t, ...change } : t)) });
  const add = () => {
    let n = item.tasks.length + 1;
    while (item.tasks.some((t) => t.id === `${item.id}-${n}`)) n++;
    onChange({ ...item, tasks: [...item.tasks, { id: `${item.id}-${n}`, title: "More work", discipline: "Security", hours: 10, after: [] }] });
  };
  const remove = (id: string) => onChange({
    ...item, tasks: item.tasks.filter((t) => t.id !== id).map((t) => ({ ...t, after: t.after.filter((a) => a !== id) })),
  });
  return (
    <div className="request">
      <label className="wide">What <Words label="What" value={item.title} onChange={(title) => onChange({ ...item, title })} /></label>
      <label>Asked by <Words label="Asked by" max={80} required={false} value={item.asked_by} onChange={(asked_by) => onChange({ ...item, asked_by })} /></label>
      <label>Wanted by <input type="date" value={item.due} onChange={(e) => e.target.value && onChange({ ...item, due: e.target.value })} /></label>
      <label className="check"><input type="checkbox" checked={item.fixed} onChange={(e) => onChange({ ...item, fixed: e.target.checked })} /> Fixed date, set from outside</label>
      {item.why && <p className="hint">{item.why}</p>}
      <div className="scroll">
        <table className="cards tasks">
          <thead><tr><th>Work</th><th>Discipline</th><th>Hours</th><th>Starts after</th><th /></tr></thead>
          <tbody>
            {item.tasks.map((t, n) => (
              <tr key={t.id}>
                <td data-label={`Work ${n + 1}`}><Words label={`Work ${n + 1}`} value={t.title} onChange={(title) => task(t.id, { title })} /></td>
                <td data-label="Discipline"><select aria-label={`Discipline ${n + 1}`} value={t.discipline}
                  onChange={(e) => task(t.id, { discipline: e.target.value as Discipline })}>
                  {DISCIPLINES.map((d) => <option key={d}>{d}</option>)}</select></td>
                <td data-label="Hours"><Num label={`Hours ${n + 1}`} value={t.hours} min={1} max={400} onChange={(hours) => task(t.id, { hours })} /></td>
                <td data-label="Starts after"><select aria-label={`Work ${n + 1} starts after`} value={t.after[0] ?? ""}
                  onChange={(e) => task(t.id, { after: e.target.value ? [e.target.value] : [] })}>
                  <option value="">nothing</option>
                  {item.tasks.map((o, k) => o.id !== t.id && <option key={o.id} value={o.id}>work {k + 1}</option>)}</select></td>
                <td><button className="quiet small" disabled={item.tasks.length === 1} aria-label={`Remove work ${n + 1}`} onClick={() => remove(t.id)}>Remove</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <button className="quiet small" disabled={item.tasks.length >= 20} onClick={add}>Add work</button>
    </div>
  );
}
