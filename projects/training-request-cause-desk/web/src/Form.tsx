import { useState } from "react";
import type { TrainingRequest } from "./types";

const TEXT: [keyof TrainingRequest, string][] = [["title", "Name of the request"], ["sponsor", "Who asks"], ["metric", "What is counted as right"]];
const NUMBER: [keyof TrainingRequest, string, number][] = [
  ["target", "Target in percent", 0.1], ["audience", "People in the audience", 1], ["course_hours", "Design hours asked", 1],
  ["seat_minutes", "Minutes per learner", 1], ["miss_cost", "Cost of one miss in dollars", 0.01]];

export function Form({ start, submit, onSave }: { start: TrainingRequest; submit: string; onSave: (r: TrainingRequest) => Promise<void> }) {
  const [r, setR] = useState(start);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (key: keyof TrainingRequest, value: unknown) => setR({ ...r, [key]: value });
  return (
    <form onSubmit={async (e) => {
      e.preventDefault(); setBusy(true); setError("");
      try { await onSave({ ...r, evidence: r.notes === start.notes ? r.evidence : null }); } catch (x) { setError((x as Error).message); }
      setBusy(false);
    }}>
      <div className="fields">
        {TEXT.map(([key, label]) => <label key={key}>{label}<input required maxLength={80} value={r[key] as string} onChange={(e) => set(key, e.target.value)} /></label>)}
        {NUMBER.map(([key, label, step]) => <label key={key}>{label}<input required type="number" min={0} step={step} value={r[key] as number}
          onChange={(e) => set(key, e.target.value === "" ? "" : Number(e.target.value))} /></label>)}
        <label className="check"><input type="checkbox" checked={r.must_do} onChange={(e) => set("must_do", e.target.checked)} /> Safety or legal requirement</label>
      </div>
      <label>What the sponsor said<textarea rows={2} maxLength={400} value={r.ask} onChange={(e) => set("ask", e.target.value)} /></label>
      <label>Results for one month, one line per person
        <textarea className="code" rows={9} spellCheck={false} value={r.csv} onChange={(e) => set("csv", e.target.value)} /></label>
      <p className="muted">A person’s <code>opportunities</code> are the times the task came up that month, <code>correct</code> the times it was done right. Paste from a spreadsheet, with the column names in the first line. Needed: <code>person, opportunities, correct</code>.
        Yes or no, as many as you have: <code>took_course, skill_check, working_tool, clear_guidance, enough_time, goal_counts_it</code>.
        Also read: <code>tenure_months</code>. Use codes, not names.</p>
      <label>Interview notes, one speaker per line, as <code>Role: what they said</code>
        <textarea rows={6} value={r.notes} onChange={(e) => set("notes", e.target.value)} /></label>
      {error && <p className="error" role="alert">{error}</p>}
      <button disabled={busy}>{submit}</button>
    </form>
  );
}
