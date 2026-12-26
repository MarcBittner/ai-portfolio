import { useState } from "react";
import type { Settings } from "./engine";
import { LAST_DAY, dayName } from "./io";

export default function Rules({ w, teams, set }: { w: Settings; teams: string[]; set: (s: Partial<Settings>, what: string, field?: string) => void }) {
  const [text, setText] = useState<Record<string, string>>({});
  /** A number field that keeps what is typed and changes the plan only when the value makes sense. */
  const field = (key: string, label: string, value: number, lo: number, hi: number, apply: (n: number) => void, whole = false) => {
    const t = text[key] ?? String(value), n = Number(t), ok = t.trim() !== "" && n >= lo && n <= hi && (!whole || Number.isInteger(n));
    return <label key={key}>{label}<input inputMode="decimal" value={t} onChange={(e) => { const v = e.target.value, m = Number(v); setText({ ...text, [key]: v }); if (v.trim() !== "" && m >= lo && m <= hi && (!whole || Number.isInteger(m)) && m !== value) apply(m); }} />{!ok && <span className="error" role="alert">Enter {whole ? "a whole number, " : ""}{lo} to {hi}. Still using {value}.</span>}</label>;
  };
  return (
    <section><h2>What you can spend, and the rule itself</h2>
      <div className="fields">
        {field("fix", "Repair hours a day before a switch", w.fixHours, 0, 200, (n) => set({ fixHours: n }, `Repairs now have ${n} h a day.`, "fix"))}
        <label>Last day for a switch<select value={w.deadline} onChange={(e) => set({ deadline: Number(e.target.value) }, `The last day for a switch is ${dayName(Number(e.target.value))}.`)}>{Array.from({ length: LAST_DAY + 1 }, (_, d) => <option key={d} value={d}>{dayName(d)}</option>)}</select></label>
        <label>Team that goes first<select value={w.pilot} onChange={(e) => set({ pilot: e.target.value }, e.target.value ? `${e.target.value} goes first.` : "No team has to go first.")}><option value="">Let the planner choose</option>{teams.map((t) => <option key={t}>{t}</option>)}</select></label>
        {Object.entries(w.desk).map(([r, v]) => field(`desk ${r}`, `Help desk hours on a switch day, ${r}`, v, 0, 200, (n) => set({ desk: { ...w.desk, [r]: n } }, `The ${r} desk has ${n} h on a switch day.`, r)))}
        {field("ticket", "Help desk hours for one locked-out person", w.ticketHours, 0.1, 8, (n) => set({ ticketHours: n }, `One locked-out person takes ${n} h.`, "ticket"))}
        {field("silent", "Days a laptop may go without a check-in", w.silentDays, 1, 90, (n) => set({ silentDays: n }, `A laptop may be silent for ${n} days.`, "silent"), true)}
        {Object.entries(w.minOs).map(([o, v]) => field(`os ${o}`, `Oldest ${o} version allowed`, v, 1, 99, (n) => set({ minOs: { ...w.minOs, [o]: n } }, `${o} must be version ${n} or newer.`, o), true))}
      </div>
    </section>
  );
}
