import { useEffect, useState } from "react";
import type { Report } from "./types";
import { KIND, shortName } from "./view";

export function Matrix({ report }: { report: Report }) {
  const last = report.steps.length;
  const [at, setAt] = useState<{ row: string; col: number } | null>(null);
  useEffect(() => setAt(null), [report]);
  const row = report.rows.find((r) => r.id === at?.row) ?? report.rows.find((r) => r.cells[last].held) ?? report.rows[0];
  const col = at && at.col <= last ? at.col : last;
  if (!row) return null;
  const cell = row.cells[col];
  const when = col === 0 ? `At ${report.start}, before any step` : `After step ${col} (${report.steps[col - 1].label})`;
  return (
    <section>
      <h2>What the attacker holds after each step</h2>
      <p>Press a square to see the route. <span className="key held" /> works for the attacker <span className="key closed" /> closed. <span className="swipe">Swipe the table sideways for later steps.</span></p>
      <div className="scroll">
        <table className="matrix">
          <thead><tr><th scope="col">Way in</th><th scope="col">Start</th>
            {report.steps.map((s, i) => <th scope="col" key={i} title={s.label}>{i + 1}</th>)}</tr></thead>
          <tbody>
            {report.rows.map((r) => (
              <tr key={r.id}>
                <th scope="row"><small>{KIND[r.kind]}</small>{shortName(r)}</th>
                {r.cells.map((c, i) => (
                  <td key={i}><button className={`cell ${c.held ? "held" : "closed"} ${r === row && i === col ? "on" : ""}`}
                    aria-label={`${shortName(r)}, ${i ? `after step ${i}` : "at the start"}: ${c.held ? "held" : "closed"}`}
                    onClick={() => setAt({ row: r.id, col: i })}>{c.held ? "in" : ""}</button></td>))}
              </tr>))}
          </tbody>
        </table>
      </div>
      <div className="why" aria-live="polite">
        <h3>{KIND[row.kind]} {row.name}: {cell.held ? "still works for the attacker" : "closed"}</h3>
        <p><small>{when}</small></p>
        {cell.held && <p className="route">{cell.why}</p>}
        <p>{row.seen ? <><b>Seen in the trail.</b> {row.seen}</> : <><b>Not seen in the trail,</b> but the policies allow it, so the plan has to close it.</>}</p>
      </div>
    </section>
  );
}
