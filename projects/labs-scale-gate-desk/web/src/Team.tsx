import type { Hire, Plan, Portfolio, Hub, Skill } from "./api";
import { hireLine, money, SKILL } from "./view";

interface Props {
  folio: Portfolio;
  plan: Plan;
  hires: Hire[];
  hireError: string;
  busy: boolean;
  onChange: (p: Portfolio) => void;
}

export function Team({ folio, plan, hires, hireError, busy, onChange }: Props) {
  const step = (hub: Hub, skill: Skill, by: number) => {
    const team = folio.teams[hub];
    const have = { ...team.have, [skill]: Math.max(team.running[skill], team.have[skill] + by) };
    onChange({ ...folio, teams: { ...folio.teams, [hub]: { ...team, have } } });
  };
  const top = Math.max(1, ...hires.map((h) => h.gain_k));
  return (
    <section className="team">
      <div>
        <h2>Where the people are</h2>
        <p>People in use each month. A dark cell is a pool with nobody left.</p>
        <div className="scroll">
          <table className="heat">
            <thead>
              <tr><th>Hub and skill</th><th>Free for new work</th>{Array.from({ length: 12 }, (_, m) => <th key={m}>{m + 1}</th>)}</tr>
            </thead>
            <tbody>
              {plan.pools.map((p) => (
                <tr key={p.hub + p.skill}>
                  <th><span className={`dot ${p.hub}`} />{p.hub}<small>{SKILL[p.skill]}</small></th>
                  <td className="stepper">
                    <button disabled={busy || p.free <= 0} aria-label={`One fewer: ${p.hub}, ${SKILL[p.skill]}`} onClick={() => step(p.hub, p.skill, -1)}>−</button>
                    <b>{p.free}</b>
                    <button disabled={busy} aria-label={`One more: ${p.hub}, ${SKILL[p.skill]}`} onClick={() => step(p.hub, p.skill, 1)}>+</button>
                  </td>
                  {p.used.map((u, m) => {
                    const full = p.free > 0 && u > p.free - 0.5;
                    return <td key={m} className={full ? "full" : u > p.free * 0.7 ? "high" : ""}>{u}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="hire">
        <h2>Who to hire next</h2>
        <label>The new person starts in month{" "}
          <select value={folio.hire_month} disabled={busy} onChange={(e) => onChange({ ...folio, hire_month: Number(e.target.value) })}>
            {Array.from({ length: 6 }, (_, m) => <option key={m} value={m}>{m + 1}</option>)}
          </select>
        </label>
        <div aria-live="polite">
          <p className="say">{hires.length === 6 ? hireLine(hires) : hireError ? "" : `Planning the year once more for each possible hire, ${hires.length} of 6 done.`}</p>
          {hireError && <p className="error">{hireError}</p>}
          <ul>
            {hires.map((h) => (
              <li key={h.hub + h.skill}>
                <span>{SKILL[h.skill].replace(/s$/, "")}, {h.hub}</span>
                <span className="track"><i className={h.hub} style={{ width: `${(100 * h.gain_k) / top}%` }} /></span>
                <b>{h.gain_k > 0 ? `+${money(h.gain_k)}` : "$0"}</b>
              </li>
            ))}
          </ul>
          <p>What the best plan gains in 12 months, before the salary.{hires.some((h) => !h.proven) && " Some searches were cut short, so these are estimates."}</p>
        </div>
      </div>
    </section>
  );
}
