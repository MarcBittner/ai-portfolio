import { useState } from "react";
import { usd, type Change } from "./story";
import type { Dose, Plan, StayPlan } from "./types";
import { DOSES, MONTHS } from "./types";

const UNITS: Record<Dose, number> = { off: 0, low: 1, medium: 2, high: 4 };

export function Voyage({ plan, changed }: { plan: Plan; changed: Change[] }) {
  const [open, setOpen] = useState<number | null>(null);
  const saved = plan.timer - plan.cost;
  return (
    <article className="voyage" aria-label={`Plan for ${plan.ship}`}>
      <header>
        <h3>{plan.ship}</h3>
        <p><b>{usd(plan.cost)}</b> expected cost, {plan.risk < 0.01 ? "under 1" : Math.round(plan.risk * 100)}% risk of barnacles, {plan.units} of {plan.budget} units used</p>
        <p className="against">
          {saved < 1 ? `The same dose in every port (${plan.timer_dose}) costs the same.` : `${usd(saved)} less than the same dose in every port (${plan.timer_dose}).`} Untreated: {usd(plan.untreated)}.
        </p>
      </header>
      <div className="wide">
        <table>
          <thead><tr><th>Stay</th><th>Dose</th><th>Slime on leaving</th></tr></thead>
          <tbody>{plan.stays.map((s, i) => {
            const was = changed.find((c) => c.stay === i);
            return [
              <tr key={i} className={was ? "changed" : ""}>
                <td><b>{s.port}</b><small>{MONTHS[s.month - 1].slice(0, 3)}, {s.days} {s.days === 1 ? "day" : "days"}</small></td>
                <td>
                  <button className="dose" aria-expanded={open === i} onClick={() => setOpen(open === i ? null : i)}>
                    <Meter dose={s.dose} />{s.dose}<span className="sr"> at {s.port}, compare other doses</span><span aria-hidden="true" className="caret">{open === i ? "▴" : "▾"}</span>
                  </button>
                  {was && <small className="was">was {was.from}</small>}
                </td>
                <td><Slime stay={s} /></td>
              </tr>,
              open === i && <tr key={`${i}-other`} className="other"><td colSpan={3}><Other plan={plan} stay={s} /></td></tr>,
            ];
          })}</tbody>
        </table>
      </div>
    </article>
  );
}

const Meter = ({ dose }: { dose: Dose }) => (
  <span className="meter" aria-hidden="true">{[1, 2, 3].map((n) => <i key={n} className={DOSES.indexOf(dose) >= n ? "on" : ""} />)}</span>
);

const Slime = ({ stay }: { stay: StayPlan }) => (
  <span className="slime">
    <span className="tube" aria-hidden="true"><s style={{ width: `${stay.untreated}%` }} /><b style={{ width: `${stay.slime}%` }} /><u /></span>
    <span>{Math.round(stay.slime)}% <small>untreated {Math.round(stay.untreated)}%</small></span>
  </span>
);

function Other({ plan, stay }: { plan: Plan; stay: StayPlan }) {
  const best = stay.other[stay.dose] ?? plan.cost;
  const text = (d: Dose) => {
    const x = stay.other[d];
    if (d === stay.dose) return "chosen";
    if (DOSES.indexOf(d) > DOSES.indexOf(stay.limit)) return "not allowed in this port";
    if (x === null) return `needs ${UNITS[d] * stay.days} units, ${plan.budget} on board`;
    return x - best < 1 ? "costs the same" : `${usd(x - best)} more`;
  };
  return (
    <div>
      <p>Cost of the whole voyage with another dose at {stay.port}, when the other ports then get the best use of the units that are left:</p>
      <dl>{DOSES.map((d) => <div key={d} className={d === stay.dose ? "best" : ""}><dt><Meter dose={d} />{d}</dt><dd>{text(d)}</dd></div>)}</dl>
    </div>
  );
}
