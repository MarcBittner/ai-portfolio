import { ROUTES } from "./Offices";
import type { Plan, Route } from "./types";
import { byCategory, one } from "./view";

export function Playbook({ plan, setRoute }: { plan: Plan; setRoute: (category: string, route: Route) => void }) {
  const unknown = new Set(plan.log.unknown);
  return (
    <section>
      <h2>Who should fix what</h2>
      <p className="soft">
        One support standard for all offices. Change a line and the seat is priced again. Shipping costs a parcel and half an hour of help desk time per ticket.
      </p>
      <div className="scroll">
        <table className="cards">
          <thead><tr><th>Ticket category</th><th className="n">On-site tickets</th><th className="n">Hours spent on site</th><th>Standard</th></tr></thead>
          <tbody>
            {byCategory(plan.needs).map((c) => (
              <tr key={c.category}>
                <td>{c.category}{unknown.has(c.category) && <small className="bad"> New category: choose a standard</small>}</td>
                <td className="n" data-label="On-site tickets">{c.tickets}</td><td className="n" data-label="Hours spent on site">{one(c.hours)}</td>
                <td data-label="Standard">
                  <select aria-label={`Standard for ${c.category}`} value={c.route} onChange={(e) => setRoute(c.category, e.target.value as Route)}>
                    {Object.entries(ROUTES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
