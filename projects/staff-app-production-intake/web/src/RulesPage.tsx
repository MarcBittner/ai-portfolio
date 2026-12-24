import type { Change } from "./App";
import { Num } from "./Num";
import type { Rules, State } from "./types";

export function RulesPage({ state, rules, change }: { state: State; rules: Rules; change: Change }) {
  const rate = (key: keyof State["rates"], label: string, max: number) =>
    <Num label={label} value={state.rates[key]} max={max} onChange={(n) => change((s) => ({ ...s, rates: { ...s.rates, [key]: n } }))} />;
  return (
    <>
      <div className="lead"><h1>The rules behind every decision</h1>
        <p>Change a value here and the plan is worked out again.</p></div>
      <section className="panel">
        <h2>What an hour is worth</h2>
        <div className="fields">
          {rate("staff", "One saved staff hour ($)", 10000)}
          {rate("engineer", "One engineer hour ($)", 10000)}
          {rate("unmeasured", "Share of a claim that counts when nobody measured it (%)", 100)}
        </div>
      </section>
      <section className="panel">
        <h2>Approved hosts</h2>
        <label>Personal data may go to these hosts and no others. One on each line.
          <textarea key={state.approved_hosts.join()} className="hosts" spellCheck={false} defaultValue={state.approved_hosts.join("\n")}
            onBlur={(e) => {
              const hosts = e.target.value.split("\n").map((h) => h.trim().toLowerCase().replace(/^https?:\/\//, "").replace(/\/.*$/, "")).filter(Boolean);
              if (hosts.join() !== state.approved_hosts.join()) change((s) => ({ ...s, approved_hosts: hosts }));
            }} /></label>
      </section>
      <h2>Tiers</h2>
      <p>One rule is enough to raise the tier: more than one user is tier 1. Personal data, changes to records, or more than 25 people is tier 2.
        Regulated data, customers, or model output that acts without a person is tier 3. The worse of the form and the code counts.</p>
      <div className="scroll"><table>
        <thead><tr><th>Tier</th><th className="n">Security review, once</th><th className="n">Support, every month</th><th>Who may accept a risk</th><th className="n">For how long</th></tr></thead>
        <tbody>{rules.tiers.map((t) => (
          <tr key={t.tier}><td>{t.tier}, {t.name.toLowerCase()}</td><td className="n">{t.security} h</td><td className="n">{t.support} h</td>
            <td>{t.approver ? `${t.approver}${t.tier < 3 ? " or higher" : ""}` : "Nobody"}</td><td className="n">{t.max_days ? `${t.max_days} days` : "–"}</td></tr>))}</tbody>
      </table></div>
      <h2>Checks</h2>
      <div className="scroll"><table>
        <thead><tr><th>Check</th><th>Asked from</th><th>Can be accepted as a risk</th><th>Who closes it</th></tr></thead>
        <tbody>{rules.controls.map((c) => (
          <tr key={c.id}><td><b>{c.id}</b> {c.title}</td><td>Tier {c.tier}</td><td>{c.until ? `Up to tier ${c.until}` : "Never"}</td>
            <td>{c.fixer === "builder" ? "The builder" : `An engineer, ${c.hours} h`}</td></tr>))}</tbody>
      </table></div>
    </>
  );
}
