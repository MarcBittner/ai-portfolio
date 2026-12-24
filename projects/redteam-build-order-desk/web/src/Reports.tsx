import { Num } from "./Num";
import type { Engagement, Plan, Report, Stage } from "./types";

const STEPS: [Stage, string][] = [["attack", "Write attacks"], ["run", "Run in sandbox"], ["grade", "Grade severity"], ["write", "Reproduce and report"]];

export function Reports({ plan, reports, edit }: { plan: Plan; reports: Report[]; edit: (id: string, change: Partial<Engagement>) => void }) {
  return (
    <section>
      <h2>Reports promised to partners</h2>
      <p className="hint">Change a scope or a date and the plan is worked out again. A report marked “must hold” is protected first.</p>
      <div className="scroll">
        <table className="cards">
          <thead><tr><th>Report</th><th>Must hold</th><th>Scenarios</th><th>Due week</th><th>Done by its date</th><th>What holds it, and the way out</th></tr></thead>
          <tbody>
            {reports.map((r) => (
              <tr key={r.id}>
                <td><b>{r.name}</b><small>{r.domain}</small></td>
                <td data-label="Must hold"><input type="checkbox" checked={r.must} aria-label={`${r.name} must hold`} onChange={(e) => edit(r.id, { must: e.target.checked })} /></td>
                <td data-label="Scenarios"><Num hide label={`Scenarios for ${r.name}`} value={r.scope} step="1" set={(scope) => edit(r.id, { scope })} /></td>
                <td data-label="Due week"><Num hide label={`Due week for ${r.name}`} value={r.due} step="1" set={(due) => edit(r.id, { due })} /></td>
                <td className="full-row">
                  <span className={r.on_time ? "tag ok" : "tag late"}>{r.on_time ? "On time" : "Late"}</span> {r.delivered} of {r.scope}
                  <div className="bar" aria-hidden><i className={r.on_time ? "ok" : "late"} style={{ width: `${(100 * r.delivered) / r.scope}%` }} /></div>
                </td>
                <td className="wide full-row">
                  {r.on_time ? <>All done in week {r.finish}.</> : (
                    <>
                      {r.why}
                      <div className="row">
                        {r.ways_out?.scope && <button className="small" onClick={() => edit(r.id, { scope: r.ways_out!.scope! })}>Agree {r.ways_out.scope} scenarios</button>}
                        {r.ways_out?.due && <button className="small" onClick={() => edit(r.id, { due: r.ways_out!.due! })}>Move to week {r.ways_out.due}</button>}
                        {!r.ways_out?.scope && !r.ways_out?.due && <em>No smaller scope or later week saves it in this order.</em>}
                      </div>
                    </>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <details>
        <summary>Hours one scenario needs at each step</summary>
        <p className="hint">With no new tool. The week’s hours at each step, divided by these, give the pace. Change them in the plan file below.</p>
        <div className="scroll"><table>
          <thead><tr><th>Report</th><th>Work starts</th>{STEPS.map(([s, name]) => <th key={s}>{name}</th>)}</tr></thead>
          <tbody>{plan.engagements.map((e) => <tr key={e.id}><td>{e.name}</td><td>Week {e.start}</td>{STEPS.map(([s]) => <td key={s}>{e.hours[s]} h</td>)}</tr>)}</tbody>
        </table></div>
      </details>
    </section>
  );
}
