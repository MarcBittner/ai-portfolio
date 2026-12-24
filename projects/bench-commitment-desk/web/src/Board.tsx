import type { Kind, Plan, Schedule } from "./types";
import { dateLines, day, hours, KIND, money, shortNames, weekStart } from "./view";

const MARK = { broken: "✕ Missed", slips: "▲ Slips", tight: "● Tight", ok: "✓ Met", new: "✓ On time" };

export default function Board({ plan, shown, today, askId, title, onEngineer, onWork }: {
  plan: Plan; shown: Schedule; today: Schedule; askId?: string; title: string;
  onEngineer: (name: string) => void; onWork: (id: string) => void;
}) {
  const all = [...plan.committed, ...plan.asks];
  const names = shortNames(all.filter((g) => shown.engagements.some((e) => e.id === g.id)));
  const byId = Object.fromEntries(shown.engagements.map((e) => [e.id, e]));
  const total = Object.values(shown.mix).reduce((a, b) => a + b, 0) || 1;
  return (
    <>
      <section className="card">
        <h2>Dates in this plan <small>{title}</small></h2>
        <div className="scroll">
          <table className="dates">
            <thead><tr><th>Work</th><th>Date</th><th>Must be ready by</th><th>Ready</th><th>Result</th><th>What happens</th></tr></thead>
            <tbody>
              {dateLines(shown, today).map(({ row, before, state, text }) => (
                <tr key={row.id} className={state}>
                  <td><button className="link" onClick={() => onWork(row.id)}>{row.label}</button>
                    <small>{row.id === askId ? "This ask" : row.promised ? "Promised" : "Internal target"}</small></td>
                  <td data-label="Date">{day(row.due)}<small>{row.date_type === "renewal" ? "first renewals" : row.date_type === "fixed" ? "fixed date" : "target"}</small></td>
                  <td data-label="Must be ready by">{day(row.ready_by)}</td>
                  <td data-label="Ready">{before && before.finish !== row.finish && <s>{day(before.finish)}</s>} {day(row.finish)}</td>
                  <td><span className={`mark ${state}`}>{MARK[state]}</span></td>
                  <td>{text}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="card">
        <h2>The bench, week by week <small>{title}</small></h2>
        <p className="legend">
          {(Object.keys(KIND) as Kind[]).map((k) => (
            <span key={k}><i className={`key ${k}`} />{KIND[k]} {Math.round(100 * (shown.mix[k] ?? 0) / total)}%</span>))}
          {askId && <span><i className="key ask" />This ask</span>}
          <span>Numbers are hours. Press a name to change hours, leave or skills.</span>
        </p>
        <div className="scroll">
          <table className="bench">
            <thead><tr><th>Engineer</th>{shown.engineers[0].cells.map((_, w) => <th key={w}>W{w + 1}<small>{day(weekStart(plan.start, w + 1))}</small></th>)}</tr></thead>
            <tbody>
              {shown.engineers.map((e) => (
                <tr key={e.name}>
                  <th><button className="link" onClick={() => onEngineer(e.name)}>{e.name}</button>
                    <small>{e.first_free_week ? `room from W${e.first_free_week}` : "no room"}</small></th>
                  {e.cells.map((c, w) => (
                    <td key={w} className={c.out ? "out" : ""}>
                      {c.out && "out"}
                      {c.parts.map((p) => (
                        <span key={p.id} className={`block ${byId[p.id].kind} ${p.id === askId ? "ask" : ""}`}
                          title={`${e.name}, week ${w + 1}: ${hours(p.hours)} on ${byId[p.id].label}`}>
                          {names[p.id]} <b>{Math.round(p.hours)}</b></span>))}
                      {c.switch > 0 && <span className="switch" title="Hours lost to switching between customers">switch {c.switch}</span>}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="note">Cost of internal delay in this plan: {money(shown.engagements.filter((g) => !g.promised).reduce((a, g) => a + g.cost, 0))}. A renewal date slips by whole months, because the next offers can only go out with the next month's renewals.</p>
      </section>
    </>
  );
}
