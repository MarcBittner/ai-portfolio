import { useState } from "react";
import type { Act } from "./App";
import type { Side, SliceState } from "./types";
import { campuses, money, stateNames } from "./view";

const lead = { role: "release-lead" as const };
const word = (s: Side) => (s.status === "W" ? "Withdrawn" : `${s.credits} cr`);

export function RowsPanel({ state, busy, act }: { state: SliceState; busy: boolean; act: Act }) {
  const [onlyApart, setOnlyApart] = useState(false);
  const [bytes, setBytes] = useState(false);
  const rows = [...state.rows].sort((a, b) => Number(a.state === "in-step") - Number(b.state === "in-step")).filter((r) => !onlyApart || r.state !== "in-step");
  const apart = state.rows.filter((r) => r.state !== "in-step").length;
  return (
    <section className="rows">
      <h2>The same students in both databases</h2>
      <p>Each college certifies credits. The term pays half the yearly award from 12 credits, the share credits / 12 below that, and nothing under 3 or after a withdrawal.</p>
      <div className="tools">
        <p>{apart === 0 ? `All ${state.rows.length} rows are in step.` : `Not in step: ${apart} of ${state.rows.length} rows.`}</p>
        <label className="tick"><input type="checkbox" checked={onlyApart} onChange={(e) => setOnlyApart(e.target.checked)} />Only rows not in step</label>
        <label className="tick"><input type="checkbox" checked={bytes} onChange={(e) => setBytes(e.target.checked)} />Show DB2 bytes</label>
        <button className="quiet" disabled={busy} onClick={() => act("POST", "/api/old-job", undefined, lead, state.owner === "new" ? "ADJ041 changed one row in DB2 and told nobody. Look at the checks." : "ADJ041 lowered one award. The old system passed the change on.")}>
          Run old job ADJ041 by hand
        </button>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr><th>Student</th><th>State</th><th>DB2</th><th className="n">DB2 pays</th><th>SQL Server</th><th className="n">Certified</th><th className="n">Yearly award</th><th className="n">Versions</th><th>College</th></tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.studentId} className={r.state}>
                <td>{r.studentId}{bytes && <code className="bytes">{r.oldBytes}</code>}</td>
                <td className="state">
                  <strong>{stateNames[r.state]}</strong>
                  {r.detail && <span>{r.detail}</span>}
                  {r.state === "changed-behind" && state.owner === "new" && (
                    <span className="choices">
                      <button className="quiet" disabled={busy} onClick={() => act("POST", `/api/certifications/${r.studentId}/resolve`, { keep: "new" }, lead, "The new service's value is kept and sent to DB2.")}>Keep {money(r.new.amount)}</button>
                      <button className="quiet" disabled={busy} onClick={() => act("POST", `/api/certifications/${r.studentId}/resolve`, { keep: "old" }, lead, "The old job's value is kept in both databases.")}>Keep the job's {money(r.old.amount)}</button>
                    </span>
                  )}
                </td>
                <td>{word(r.old)}</td>
                <td className="n">{money(r.old.amount)}</td>
                <td>{word(r.new)}</td>
                <td className="n">{money(r.new.amount)}</td>
                <td className="n">{money((state.owner === "new" ? r.new : r.old).annual)}</td>
                <td className="n">{r.old.version} / {r.new.version}</td>
                <td>{campuses[r.campus]}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
