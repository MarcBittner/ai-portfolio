import { useState } from "react";
import { sampleFiles } from "./api";
import type { Files, Rules } from "./types";

const FIELDS: { key: keyof Rules; label: string; min: number; max: number; step: number }[] = [
  { key: "margin", label: "Extra failures you accept, in points", min: 1, max: 20, step: 0.5 },
  { key: "min_changes", label: "Comparable changes needed on each side", min: 10, max: 500, step: 1 },
  { key: "pace", label: "Careful review pace, lines an hour", min: 50, max: 2000, step: 10 },
  { key: "skim_limit", label: "Skimmed reviews allowed, in %", min: 0, max: 100, step: 1 },
  { key: "growth", label: "Extra code expected from one step wider, in %", min: 0, max: 200, step: 5 },
];

export function RulesForm({ rules, busy, onApply }: { rules: Rules; busy: boolean; onApply: (r: Rules) => void }) {
  const [draft, setDraft] = useState<Record<string, string>>(() => Object.fromEntries(Object.entries(rules).map(([k, v]) => [k, String(v)])));
  return (
    <details className="panel">
      <summary>The rules behind the advice</summary>
      <form className="rules" onSubmit={(e) => { e.preventDefault(); onApply(Object.fromEntries(Object.entries(draft).map(([k, v]) => [k, Number(v)])) as unknown as Rules); }}>
        {FIELDS.map((f) => <label key={f.key}>{f.label}
          <input type="number" min={f.min} max={f.max} step={f.step} required value={draft[f.key]} onChange={(e) => setDraft({ ...draft, [f.key]: e.target.value })} /></label>)}
        <button disabled={busy}>Apply rules</button>
      </form>
      <p className="small">A review counts as skimmed when it went more than twice as fast as the careful pace, on changes over 50 lines.
        A team narrows when its failure gap is above zero beyond chance, or when less than three quarters of its code can be reviewed.
        The last figure is an assumption to set from your own experience.</p>
    </details>
  );
}

export function OwnData({ files, busy, onReview }: { files: Files | null; busy: boolean; onReview: (f: Files) => Promise<boolean> }) {
  const [changes, setChanges] = useState(files?.changes_csv ?? "");
  const [reviewers, setReviewers] = useState(files?.reviewers_csv ?? "");
  const [asOf, setAsOf] = useState(files?.as_of ?? "");
  const [message, setMessage] = useState("");
  const read = async (list: FileList | null, set: (t: string) => void) => { if (list?.[0]) set(await list[0].text()); };
  const fill = async () => {
    try {
      const s = await sampleFiles();
      setChanges(s.changes_csv); setReviewers(s.reviewers_csv); setAsOf("2026-12-07"); setMessage("Sample loaded. Edit it, then press Review my files.");
    } catch (e) { setMessage((e as Error).message); }
  };
  const go = async () => {
    const ok = await onReview({ changes_csv: changes, reviewers_csv: reviewers, ...(asOf ? { as_of: asOf } : {}) });
    setMessage(ok ? "Reviewed. Every figure above now comes from your files. Set each team's present use in its panel." : "Not reviewed. The reasons are listed above the table of teams.");
    if (ok) window.scrollTo({ top: 0, behavior: "smooth" });
  };
  return (
    <details className="panel">
      <summary>Use your own changes and reviewers</summary>
      <p>Two CSV files with a header line. Comma, semicolon and tab all work.</p>
      <label>Changes: <code>id, team, area, risk (low or high), author, reviewer, ai (yes or no), lines, review_minutes, merged (2026-02-01), failed (yes or no)</code>, and <code>cycle_hours</code> if you have it
        <textarea rows={7} spellCheck={false} value={changes} onChange={(e) => setChanges(e.target.value)} /></label>
      <input type="file" accept=".csv,text/csv,text/plain" aria-label="Changes file" onChange={(e) => read(e.target.files, setChanges)} />
      <label>Reviewers: <code>reviewer, team, hours_per_week, areas (a;b)</code>
        <textarea rows={5} spellCheck={false} value={reviewers} onChange={(e) => setReviewers(e.target.value)} /></label>
      <input type="file" accept=".csv,text/csv,text/plain" aria-label="Reviewers file" onChange={(e) => read(e.target.files, setReviewers)} />
      <p><label>Review date, if not the day after the last merge <input type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} /></label></p>
      <p><button onClick={fill} disabled={busy}>Fill in the sample</button>{" "}
        <button className="primary" onClick={go} disabled={busy || !changes.trim() || !reviewers.trim()}>Review my files</button></p>
      <p role="status">{message}</p>
    </details>
  );
}
