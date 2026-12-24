import { short } from "./model/calendar";
import type { Plan, Run } from "./model/types";
import { and, days, LOAD_DAYS, loads } from "./model/words";

export function People({ plan, run }: { plan: Plan; run: Run }) {
  const list = loads(plan, run);
  return (
    <section>
      <h2>Who carries it</h2>
      <p>Load is the work in hand, own code and planned approvals, as a share of the days left in the next {LOAD_DAYS} working days after on-call weeks, absence and coaching.</p>
      <div className="scroll">
        <table className="people">
          <thead><tr><th>Person</th><th>Load</th><th>Only one who may approve</th><th>Work in hand</th><th>Days left</th><th>On call from</th><th>Team</th></tr></thead>
          <tbody>
            {list.map((p) => {
              const load = p.free ? Math.round((100 * p.planned) / p.free) : p.planned ? Infinity : 0;
              return (
                <tr key={p.person}>
                  <td><b>{p.person}</b></td>
                  <td className={load > 100 ? "late" : ""}>
                    <span className="meter"><i className={load > 100 ? "over" : ""} style={{ width: `${Math.min(100, load)}%` }} /></span>
                    {load === Infinity ? "✕ no days left" : `${load > 100 ? "✕ " : ""}${load}%`}
                  </td>
                  <td className={p.soleFor.length ? "late" : ""}>{p.soleFor.length ? and(p.soleFor) : ""}</td>
                  <td>{days(p.planned)}</td><td>{days(p.free)}</td>
                  <td>{p.onCall.map(short).join(", ")}</td><td>{p.team}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
