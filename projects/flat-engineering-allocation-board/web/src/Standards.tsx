import { useState } from "react";
import { api } from "./api";
import type { Fields, Standards as Data, Verdict } from "./types";

export default function Standards({ standards, fields }: { standards: Data; fields: Fields }) {
  const [mine, setMine] = useState<Record<string, string>>(
    () => Object.fromEntries(Object.entries(fields).map(([k, f]) => [k, Object.keys(f.options)[0]])));
  const [verdict, setVerdict] = useState<Verdict>();
  const [error, setError] = useState("");
  const check = () => api<Verdict>("/api/changes", { change: mine })
    .then((v) => { setVerdict(v); setError(""); }).catch((e: Error) => setError(e.message));

  return (
    <section>
      <h2>Do independent teams still fit together?</h2>
      <p>{standards.blocked} of {standards.changes.length} changes in flight break a shared standard.</p>
      <ul data-testid="conflicts">{standards.conflicts.map((c) => <li key={c} className="bad">{c}</li>)}</ul>
      <div className="scroll">
        <table>
          <thead><tr><th>Team and change</th><th>Standard broken and fix</th></tr></thead>
          <tbody>
            {standards.changes.map((c) => (
              <tr key={c.team}>
                <th scope="row">{c.team}<small>{c.title}</small></th>
                <td>{c.findings.length === 0 ? <span className="good">Meets all five</span> : c.findings.map((f) => (
                  <p key={f.standard}><b className="bad">{f.standard}</b> ({f.control}). {f.fix}</p>
                ))}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3>Check a change before it is built</h3>
      <div className="people">
        {Object.entries(fields).map(([key, f]) => (
          <label key={key}>{f.label}
            <select value={mine[key]} onChange={(e) => { setMine({ ...mine, [key]: e.target.value }); setVerdict(undefined); }}>
              {Object.entries(f.options).map(([v, text]) => <option key={v} value={v}>{text}</option>)}
            </select>
          </label>
        ))}
      </div>
      <button onClick={check}>Check this change</button>
      {error && <p className="bad" role="alert">{error}</p>}
      {verdict && (
        <div data-testid="verdict">
          {verdict.findings.length + verdict.conflicts.length === 0 && <p className="good">Fits: no standard broken and no new conflict.</p>}
          {verdict.findings.map((f) => <p key={f.standard}><b className="bad">{f.standard}</b> ({f.control}). {f.fix}</p>)}
          {verdict.conflicts.map((c) => <p key={c} className="bad">{c}</p>)}
        </div>
      )}
    </section>
  );
}
