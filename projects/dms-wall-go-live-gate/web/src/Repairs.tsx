import type { Tried } from "./App";
import type { Report } from "./types";
import { count, effect } from "./view";

export function Repairs({ report, tried, busy, onRepair, onUndo }: {
  report: Report; tried: Tried[]; busy: boolean; onRepair: (fix: string) => void; onUndo: () => void;
}) {
  const { breach, missing } = report.totals;
  const last = tried.at(-1);
  return (
    <section className="panel" id="repairs">
      <h2>Repairs, in the safest order</h2>
      <p role="status"><b>Now: {report.verdict.title}.</b> {count(breach, "breach", "breaches")}, {missing} missing.</p>
      {report.plan.length === 0 ? (
        <p>{breach || missing ? "No repair in this tool helps with what is left. Write a ticket for it, or hold the workspace back." : "Nothing left to repair."}</p>
      ) : (
        <>
          <p className="hint">Each repair is tried on a copy of the exports. The order matters: a repair that brings in more documents before the walls work opens new breaches.</p>
          <div className="scroll">
            <table className="plan">
              <thead><tr><th scope="col">Repair</th><th scope="col">Who does it</th><th scope="col">Breaches if done now</th><th scope="col">Left when done in this order</th><th /></tr></thead>
              <tbody>
                {report.plan.map((s, i) => {
                  const e = s.now && effect(breach, s.now.breach);
                  return (
                    <tr key={s.fix}>
                      <th scope="row">{i + 1}. {s.title}<small>{s.does}</small></th>
                      <td data-side="Who does it">{s.owner}</td>
                      <td data-side="Breaches if done now">{e ? <span className={`effect ${e.tone}`}>{e.text}</span> : "Needed after an earlier repair"}</td>
                      <td data-side="Left when done in this order">{count(s.breach, "breach", "breaches")}, {s.missing} missing</td>
                      <td><button className={e?.tone === "bad" ? "risky" : ""} disabled={busy || !s.now} aria-label={`Try it: ${s.title}`} onClick={() => onRepair(s.fix)}>Try it</button></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
      {report.holds.length > 0 && (
        <div className="row holds">
          <span>Or launch without a workspace that has breaches:</span>
          {report.holds.map((w) => <button key={w} className="quiet" disabled={busy} onClick={() => onRepair(`hold:${w}`)}>Hold back {w}</button>)}
        </div>
      )}
      {last && (
        <div className="tried">
          <div className="row">
            <b>Tried: {tried.map((t) => t.title).join(", then ")}</b>
            <button className="quiet" disabled={busy} onClick={onUndo}>Undo last</button>
          </div>
          <details>
            <summary>What the last repair changed in the exports</summary>
            {last.changes.map((c) => (
              <div key={c.file}><b>{c.file}</b><pre tabIndex={0}>{c.lines.join("\n")}{c.more > 0 && `\n… and ${c.more} more lines`}</pre></div>
            ))}
          </details>
        </div>
      )}
    </section>
  );
}
