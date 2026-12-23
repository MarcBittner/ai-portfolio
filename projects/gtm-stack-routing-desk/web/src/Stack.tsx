import type { Audit } from "./types";
import { byMoney, usd } from "./view";

type Props = { audit: Audit; overrides: Record<string, string>; setOverrides: (o: Record<string, string>) => void };

export default function Stack({ audit, overrides, setOverrides }: Props) {
  const t = audit.totals;
  return (
    <section>
      <div className="cards">
        <div><b>{usd(t.annual_spend)}</b><span>a year across {t.tools} tools</span></div>
        <div className="good"><b data-testid="savings">{usd(t.annual_savings)}</b><span>saved by cutting or consolidating {t.tools_dropped}</span></div>
        <div><b>{t.decide_within_90_days}</b><span>of those renew within 90 days</span></div>
        <div><b>{t.no_owner}</b><span>tools with no owner</span></div>
      </div>
      <p>Each call is suggested from seat use, overlap and the path into the CRM. Change any call and the totals follow.{" "}
        <button onClick={() => setOverrides({})}>Reset calls</button></p>
      <div className="scroll">
        <table>
          <thead><tr><th>Tool</th><th>Call</th><th>Why</th><th>Cost a year</th><th>Seats used</th><th>Per active user</th><th>Owner</th><th>Into the CRM</th><th>Renews in</th></tr></thead>
          <tbody>
            {byMoney(audit.tools).map((r) => (
              <tr key={r.name}>
                <td><b>{r.name}</b><small>{r.job}</small></td>
                <td>
                  <select aria-label={`Call for ${r.name}`} value={r.verdict} className={`v-${r.verdict.split(" ")[0]}`}
                    onChange={(e) => setOverrides({ ...overrides, [r.name]: e.target.value })}>
                    {["Keep", "Cut", "Consolidate", "Fix integration"].map((v) => <option key={v}>{v}</option>)}
                  </select>
                </td>
                <td className="why">{r.reason}</td>
                <td>{usd(r.cost)}</td>
                <td>{r.active} of {r.seats}</td>
                <td>{usd(r.cost_per_user)}</td>
                <td>{r.owner || <em className="bad">No owner</em>}</td>
                <td>{r.path}</td>
                <td className={r.renews_in <= 90 ? "soon" : ""}>{r.renews_in} days</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
