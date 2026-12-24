import { count, hours, type Review } from "./api";

export function Sites({ r, goal, replyHours, show }: { r: Review; goal: number; replyHours: number; show: (s: string) => void }) {
  return (
    <section>
      <h2>Lost working time by site</h2>
      <p className="hint">A blocked person loses each working hour until the ticket is solved, a slowed person a third of it. A ticket that
        stops 11 people counts 11 times. Outside office hours, at most two hours count.</p>
      <div className="scroll"><table>
        <thead><tr><th>Site</th><th className="n">Staff</th><th className="n">Tickets</th><th className="n">Lost, as covered today</th><th className="n">Lost, with your plan</th>
          <th className="n">A week per 100 staff</th><th className="n">Rating so far</th><th></th></tr></thead>
        <tbody>{r.sites.map((s) => (
          <tr key={s.site}><td data-l=""><b>{s.site}</b></td><td className="n" data-l="Staff">{s.staff}</td><td className="n" data-l="Tickets">{s.tickets}</td>
            <td className="n" data-l="Lost, as covered today">{hours(s.today)}</td><td className="n" data-l="Lost, with your plan"><b>{hours(s.lost)}</b></td>
            <td className={s.rate > goal ? "n warn" : "n"} data-l="A week per 100 staff">{hours(s.rate)}{s.rate > goal ? ", over" : ", inside"}</td>
            <td className="n" data-l="Rating so far">{s.rating === null ? "none" : `${s.rating} of 5`}</td>
            <td><button onClick={() => show(s.site)}>Show tickets</button></td></tr>))}</tbody>
      </table></div>
      <p>{Math.round(r.replyMet * 100)} percent of tickets are picked up within {count(replyHours, "working hour")} of the site. Ratings are from the log and do not change with the plan.</p>
    </section>
  );
}
