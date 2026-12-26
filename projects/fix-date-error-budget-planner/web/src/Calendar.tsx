import type { Plan } from "./types";

export function Calendar({ plan }: { plan: Plan }) {
  return (
    <section>
      <h2>The plan, day by day</h2>
      <p className="soft">White days have a change window. The small number is the error budget left at the end of that day, in
        minutes, over the last 28 days. An old outage stops counting after 28 days, so the number can rise.
        <span className="phone"> Slide the table sideways to see all 14 days.</span></p>
      <div className="scroll"><table className="cal">
        <thead><tr><th>Client</th>{plan.days.map((d) => <th key={d}>{d.split(" ").slice(0, 1)}<br />{d.split(" ").slice(1).join(" ")}</th>)}</tr></thead>
        <tbody>{plan.clients.map((c) => (
          <tr key={c.id}><th>{c.name}<small>{c.slo}%, {c.allowance} min{c.counts ? `, ${c.reserve} kept in reserve` : ", planned work not counted"}</small></th>
            {c.days.map((d, i) => (
              <td key={plan.days[i]} className={d.closed ? `closed ${d.closed.replace(" ", "-")}` : "open"} title={d.closed || "change window"}>
                {plan.changes.filter((x) => x.client === c.id && x.day === i).map((x) => (
                  <div key={x.id} className={`chip ${x.state === "late" ? "late" : ""}`}><b>{x.title}</b>
                    <span>{x.engineer}, {x.downtime} min{x.state === "late" ? ", late" : ""}</span></div>))}
                {(d.closed === "freeze" || d.closed === "notice") && <i>{d.closed}</i>}
                <span className={d.left < 0 ? "left over" : "left"}>{d.left}</span>
              </td>))}
          </tr>))}</tbody>
      </table></div>
      <h2>Who has hours left</h2>
      <div className="scroll"><table>
        <thead><tr><th>Engineer</th><th>Week 1</th><th>Week 2</th></tr></thead>
        <tbody>{plan.people.map((p) => (
          <tr key={p.id}><th>{p.name}</th>{[0, 1].map((w) => (
            <td key={w}><meter min={0} max={p.hours[w] || 1} value={p.used[w]} aria-hidden="true" /> {p.used[w]} of {p.hours[w]} h</td>))}</tr>))}</tbody>
      </table></div>
    </section>
  );
}
