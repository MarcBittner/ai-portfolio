import { Fragment, useState } from "react";
import type { Need, Option, Plan, Route } from "./types";
import { byCategory, coverText, one } from "./view";

export const ROUTES: Record<Route, string> = { hands: "Needs hands", desk: "Help desk", ship: "Ship a part" };

export function Offices({ plan, shown, reference }: { plan: Plan; shown: Option; reference: Option }) {
  const [open, setOpen] = useState<string | null>(null);
  const before = new Map(reference.offices.map((o) => [o.office, o]));
  const now = new Map(shown.offices.map((o) => [o.office, o]));
  const refName = reference.city ? `Seat in ${reference.city}` : "No new seat";
  return (
    <section>
      <h2>Offices, busiest first by on-site tickets</h2>
      <p className="soft">Press an office to see what its tickets were and why it is covered this way.</p>
      <p className="swipe">Swipe the table sideways for more columns.</p>
      <div className="scroll">
        <table className="wide">
          <thead>
            <tr>
              <th>Office</th><th className="n">People</th><th className="n">On-site tickets</th><th className="n">Of these, help desk work</th>
              <th className="n">Hands-on hours a week</th><th className="n">Visits a week</th><th>{refName}</th>
              <th>{shown === reference ? "Shown plan" : shown.city ? `Seat in ${shown.city}` : "No seat"}</th>
            </tr>
          </thead>
          <tbody>
            {[...plan.needs].sort((a, b) => b.onsite - a.onsite).map((n) => {
              const a = coverText(before.get(n.office)), b = coverText(now.get(n.office));
              return (
                <Fragment key={n.office}>
                  <tr className={open === n.office ? "on" : ""}>
                    <td><button className="link" aria-expanded={open === n.office} onClick={() => setOpen(open === n.office ? null : n.office)}>{n.office}</button></td>
                    <td className="n">{n.people}</td><td className="n">{n.onsite}</td>
                    <td className="n">{n.onsite ? Math.round((n.walkup_tickets / n.onsite) * 100) : 0}%</td>
                    <td className="n">{one(n.hands)}</td><td className="n">{one(n.visits)}</td>
                    <td>{a}</td><td>{a === b ? b : <b>{b}</b>}</td>
                  </tr>
                  {open === n.office && <tr className="why"><td colSpan={8}><Why need={n} text={now.get(n.office)?.why ?? ""} /></td></tr>}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Why({ need, text }: { need: Need; text: string }) {
  const rows = byCategory([need]);
  const most = Math.max(...rows.map((r) => r.hours), 0.01);
  return (
    <>
      <p>{text}</p>
      <ul className="mix">
        {rows.map((r) => (
          <li key={r.category}>
            <span>{r.category}</span>
            <span className="meter"><span className={r.route} style={{ width: `${(r.hours / most) * 100}%` }} /></span>
            <span>{r.tickets} tickets, {one(r.hours)} h. {ROUTES[r.route]}</span>
          </li>
        ))}
      </ul>
    </>
  );
}
