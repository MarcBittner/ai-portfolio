import { ROUTES } from "./Offices";
import type { Plan, Route } from "./types";
import { byCategory, one } from "./view";

export function Playbook({ plan, setRoute }: { plan: Plan; setRoute: (category: string, route: Route) => void }) {
  const unknown = new Set(plan.log.unknown);
  return (
    <section>
      <h2>Who should fix what</h2>
      <p className="soft">
        This is the field support standard. Every change prices the seat again. Shipping costs a parcel and half an hour of help desk time per ticket.
      </p>
      <div className="scroll">
        <table>
          <thead><tr><th>Ticket category</th><th className="n">On-site tickets</th><th className="n">Hours spent on site</th><th>Standard</th></tr></thead>
          <tbody>
            {byCategory(plan.needs).map((c) => (
              <tr key={c.category}>
                <td>{c.category}{unknown.has(c.category) && <small className="bad"> New category: choose a standard</small>}</td>
                <td className="n">{c.tickets}</td><td className="n">{one(c.hours)}</td>
                <td>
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
