import type { Plan } from "./api";
import { day } from "./words";

export function Hours({ plan }: { plan: Plan }) {
  return (
    <section aria-labelledby="hours">
      <h2 id="hours">Who is overloaded</h2>
      <div className="scroll">
        <table className="hours">
          <thead>
            <tr>
              <th>Person</th><th>If nobody decides</th>
              {plan.week_starts.map((w, n) => <th key={w}>{n === 0 ? "Planned, " : ""}{day(w).slice(4)}</th>)}
            </tr>
          </thead>
          <tbody>
            {plan.people.map((p) => (
              <tr key={p.name}>
                <th scope="row">{p.name}<small>{p.role}</small></th>
                <td className={p.alone?.short ? "short" : "fits"}>
                  {!p.alone ? "Not used" : p.alone.short ? <><b>{p.alone.short} h short</b><small>by {day(p.alone.by!)}</small></> : "Fits"}
                </td>
                {p.weeks.map((w, n) => {
                  const share = p.room[n] ? w / p.room[n] : 0;
                  return (
                    <td key={n}>
                      <span className="bar"><i style={{ width: `${Math.min(share, 1) * 100}%` }} className={share > 0.95 ? "full" : ""} /></span>
                      <small>{Math.round(w)} of {Math.round(p.room[n])} h</small>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="fine">If nobody decides: owners keep their work and do it in order of date. Work without an owner goes to
        someone on the team who has the skill, first to one who knows the college.</p>
    </section>
  );
}
