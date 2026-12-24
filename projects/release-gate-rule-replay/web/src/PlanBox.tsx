import { NumberField } from "./NumberField";
import type { Costs, Plan } from "./types";
import { plural, signed } from "./view";

interface Props { plan: Plan; costs: Costs; onCosts: (c: Partial<Costs>) => void; onReplay: () => void }

export function PlanBox({ plan, costs, onCosts, onReplay }: Props) {
  const name = (id: string) => [...plan.chosen, ...plan.left].find((r) => r.id === id)?.text ?? id;
  const step = plan.next_step;
  return (
    <section id="days">
      <h2>Where the engineer days should go</h2>
      <p>A gate sees only what the tests show it. These repairs, together, would have been worth most over the same weeks.
        Each team then switches the gate on only where it pays.</p>
      <div className="row">
        <NumberField label="Engineer days to spend" value={costs.days} min={0} max={1000} onChange={(n) => onCosts({ days: n })} />
      </div>
      <details>
        <summary>Days each kind of repair takes</summary>
        <div className="grid">
          <NumberField label="First test for a flow" value={costs.new_test} min={0.5} max={200} onChange={(n) => onCosts({ new_test: n })} />
          <NumberField label="Make a green test check more" value={costs.stronger_test} min={0.5} max={200} onChange={(n) => onCosts({ stronger_test: n })} />
          <NumberField label="Steady a noisy test" value={costs.steady_test} min={0.5} max={200} onChange={(n) => onCosts({ steady_test: n })} />
          <NumberField label="Working environment" value={costs.working_env} min={0.5} max={200} onChange={(n) => onCosts({ working_env: n })} />
        </div>
      </details>
      {plan.chosen.length > 0 ? (
        <>
          <ol className="repairs">
            {plan.chosen.map((c) => <li key={c.id}><b>{c.text[0]!.toUpperCase() + c.text.slice(1)}</b><small>{c.teams.join(", ")}: {plural(c.days, "day")}, {signed(c.gain)} hours</small></li>)}
          </ol>
          <p>{plural(plan.days_used, "day")} used. From {plan.base} hours for this rule, on only where it pays, to <b>{plan.value} hours</b> with the repairs.
            Gate on for {plan.teams_on.join(", ") || "no team"}.</p>
          <p><button className="main" onClick={(e) => { if (e.detail < 2) onReplay(); /* a double click buys once */ }}>Replay with these repairs</button></p>
        </>
      ) : <p><b>{plan.left.some((l) => l.gain > 0) ? "No repair that would help fits in these days." : "No repair in the records would make this rule worth more."}</b></p>}
      {step && <p>{plural(step.extra_days, "more day")} would add: {step.adds.map(name).join("; ")}
        {step.drops.length > 0 && <>, in place of: {step.drops.map(name).join("; ")}</>}. That makes {step.value} hours.</p>}
      {plan.left.length > 0 && (
        <details>
          <summary>Not bought: {plural(plan.left.length, "repair")}</summary>
          <ul>{plan.left.map((c) => <li key={c.id}>{c.text}: {plural(c.days, "day")}, {c.gain > 0 ? `${signed(c.gain)} hours on top of the plan` : "adds nothing under this rule"}</li>)}</ul>
          {plan.not_weighed > 0 && <p>{plural(plan.not_weighed, "smaller repair")} not weighed.</p>}
        </details>
      )}
      <p className="hint">Best case: a repaired or new test is taken to catch the defect that got past it.</p>
    </section>
  );
}
