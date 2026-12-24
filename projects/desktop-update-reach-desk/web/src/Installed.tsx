import { useState } from "react";
import { formatInstalled, parseInstalled, splitNames } from "./core/installed.ts";
import type { InstalledGroup } from "./core/types.ts";

interface Props {
  groups: InstalledGroup[];
  day: string;
  onDay: (day: string) => void;
  onChange: (groups: InstalledGroup[]) => void;
}

export function Installed({ groups, day, onDay, onChange }: Props) {
  const [csv, setCsv] = useState<string | null>(null);
  const [problems, setProblems] = useState<string[]>([]);
  const edit = (index: number, part: Partial<InstalledGroup>) => onChange(groups.map((g, i) => (i === index ? { ...g, ...part } : g)));
  const count = (value: string, max: number) => Math.min(max, Math.max(0, Math.floor(Number(value) || 0)));
  const apply = () => {
    const read = parseInstalled(csv ?? "");
    setProblems(read.problems);
    // All or nothing: a half-read list would show a release as safer than it is.
    if (!read.problems.length) {
      onChange(read.groups);
      setCsv(null);
    }
  };
  return (
    <section aria-labelledby="installed">
      <h2 id="installed">Installed copies</h2>
      <p>
        How many copies run each version, from your own update log or statistics. The last column is <code>publisherName</code> in the installed
        app's <code>app-update.yml</code> on Windows, empty if it has none, and the Team ID on macOS. To add or remove rows, use Edit as CSV.
      </p>
      <div className="fields"><label>Release day<input type="date" value={day} onChange={(e) => e.target.value && onDay(e.target.value)} /></label></div>
      <div className="scroll">
        <table>
          <thead><tr><th>Platform</th><th>Version</th><th>System</th><th>Copies</th><th>Opened in a week, %</th><th>Accepts updates signed by</th></tr></thead>
          <tbody>
            {groups.map((g, i) => (
              <tr key={i}>
                <th scope="row">{g.platform === "win" ? "Windows" : "macOS"} {g.arch}</th>
                <td>{g.version}</td>
                <td>{g.os}</td>
                <td><input type="number" min={0} placeholder="0" aria-label={`Copies on row ${i + 1}`} value={g.users || ""} onChange={(e) => edit(i, { users: count(e.target.value, 1e9) })} /></td>
                <td><input type="number" min={0} max={100} aria-label={`Weekly share on row ${i + 1}`} value={Math.round(g.weeklyOpen * 100)} onChange={(e) => edit(i, { weeklyOpen: count(e.target.value, 100) / 100 })} /></td>
                <td><Names value={g.trusts} label={`Signer on row ${i + 1}`} onChange={(trusts) => edit(i, { trusts })} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {csv === null ? (
        <div className="row"><button type="button" onClick={() => setCsv(formatInstalled(groups))}>Edit as CSV</button></div>
      ) : (
        <>
          <textarea aria-label="Installed copies as CSV" rows={10} spellCheck={false} wrap="off" value={csv} onChange={(e) => setCsv(e.target.value)} />
          {problems.length > 0 && <ul className="error" role="alert">{problems.map((p) => <li key={p}>{p}</li>)}</ul>}
          <div className="row">
            <button type="button" className="main" onClick={apply}>Use this list</button>
            <button type="button" onClick={() => { setCsv(null); setProblems([]); }}>Cancel</button>
          </div>
        </>
      )}
    </section>
  );
}

/** Keeps the text as typed, so that a separator can be entered without being tidied away. */
function Names({ value, label, onChange }: { value: string[]; label: string; onChange: (names: string[]) => void }) {
  const [draft, setDraft] = useState<string | null>(null);
  return (
    <input className="names" aria-label={label} value={draft ?? value.join(" | ")} placeholder="checks no name"
      onChange={(e) => { setDraft(e.target.value); onChange(splitNames(e.target.value)); }} onBlur={() => setDraft(null)} />
  );
}
