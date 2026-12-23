import { useState } from "react";

import type { Rules, Run } from "./types";
import { usd, worstFirst } from "./view";

type Props = { run: Run; rules: Rules; setRules: (r: Rules) => void; start: Rules };

const TOGGLES = [
  ["partner_to_manager", "Send partner referrals to the partner manager"],
  ["tier1_to_owner", "Send tier 1 accounts to their named owner"],
  ["skip_away_reps", "Skip reps who are on leave"],
  ["escalate_missed", "Reassign a lead that passes its SLA"],
] as const;
const NUMBERS = [
  ["mql_score", "MQL score", 0, 100],
  ["sla_tier1", "Tier 1 SLA (hours)", 1, 72],
  ["sla_tier2", "Tier 2 SLA (hours)", 1, 72],
  ["sla_tier3", "Tier 3 SLA (hours)", 1, 96],
] as const;

async function downloadSkill(rules: Rules) {
  const r = await fetch("/api/skill", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(rules) });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([await r.text()], { type: "text/markdown" }));
  a.download = "SKILL.md";
  a.click();
  URL.revokeObjectURL(a.href);
}

export default function Routing({ run, rules, setRules, start }: Props) {
  const [missedOnly, setMissedOnly] = useState(true);
  const s = run.summary;
  return (
    <section>
      <div className="cards">
        <div><b data-testid="sla">{s.within_sla_pct}%</b><span>of {s.mql} MQLs touched within SLA</span></div>
        <div><b>{s.median_hours} h</b><span>median speed to lead</span></div>
        <div><b>{s.unassigned}</b><span>left in the unassigned queue</span></div>
        <div className="good"><b>{usd(s.pipeline)}</b><span>pipeline from {s.sql} SQLs</span></div>
      </div>
      <fieldset>
        <legend>Rules</legend>
        {TOGGLES.map(([key, label]) => (
          <label key={key}><input type="checkbox" checked={rules[key]} onChange={(e) => setRules({ ...rules, [key]: e.target.checked })} /> {label}</label>
        ))}
        <div className="numbers">
          {NUMBERS.map(([key, label, min, max]) => (
            <label key={key}>{label}
              <input type="number" min={min} max={max} value={rules[key]}
                onChange={(e) => { const n = Number(e.target.value); if (n >= min && n <= max) setRules({ ...rules, [key]: Math.round(n) }); }} />
            </label>
          ))}
        </div>
        <button onClick={() => setRules(start)}>Back to today's rules</button>
      </fieldset>
      <h2>Leads</h2>
      <label><input type="checkbox" checked={missedOnly} onChange={(e) => setMissedOnly(e.target.checked)} /> Show only missed SLAs ({s.missed_sla})</label>
      <div className="scroll tall">
        <table>
          <thead><tr><th>Lead</th><th>Tier</th><th>Source</th><th>Owner</th><th>Rule that matched</th><th>First touch</th><th>SLA</th><th>SQL</th></tr></thead>
          <tbody>
            {worstFirst(run.leads, missedOnly).map((l) => (
              <tr key={l.id}>
                <td>{l.id}</td><td>{l.tier}</td><td>{l.source}</td><td>{l.owner}</td><td className="why">{l.rule}</td>
                <td className={l.met ? "" : "soon"}>{l.hours} h</td><td>{l.sla} h</td><td>{l.sql ? "Yes" : "No"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h2>SOP for these rules</h2>
      <button onClick={() => downloadSkill(rules)}>Download as a Claude skill</button>
      <pre data-testid="sop">{run.sop}</pre>
    </section>
  );
}
