import { hours, MONTHS, SKILLS, type Plan } from "./plan";

const NAME = { systems: "Systems", support: "Support", security: "Security", data: "Data" };

export function TeamHours({ plan }: { plan: Plan }) {
  const top = Math.max(1, ...plan.months.map((m) => Math.max(m.used, m.room + m.contractor)));
  return (
    <section aria-labelledby="team">
      <h2 id="team">Where the team’s hours go</h2>
      <p className="dim">Hours needed for projects and upkeep, of the hours left after daily work. The bar is what is needed, the line is what there is.</p>
      <div className="scroll">
        <table className="team">
          <thead><tr><th>Skill</th>{MONTHS.map((m) => <th key={m}>Month {m}</th>)}</tr></thead>
          <tbody>
            {SKILLS.map((s) => (
              <tr key={s}><th>{NAME[s]}</th>
                {plan.months.filter((m) => m.skill === s).map((m) => {
                  const have = m.room + m.contractor;
                  const short = m.used - have > 0.05;
                  return (
                    <td key={m.month} className={short ? "over" : ""} title={`${NAME[s]}, month ${m.month}: ${hours(m.used)} hours needed, ${hours(m.room)} left after daily work${m.contractor ? `, ${hours(m.contractor)} from a contractor` : ""}`}>
                      <b>{hours(Math.max(0, m.used))}</b> of {hours(Math.max(0, have))}
                      <span className="meter"><i style={{ width: `${(Math.max(0, m.used) / top) * 100}%` }} /><u style={{ left: `${(Math.max(0, have) / top) * 100}%` }} /></span>
                      {short && <small>{hours(m.used - have)} short</small>}
                      {have < -0.5 && <small>daily work alone is {hours(-have)} over</small>}
                      {m.used < -0.5 && <small>{hours(-m.used)} more freed</small>}
                      {m.contractor > 0 && <small className="dim">{hours(m.contractor)} contractor</small>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
