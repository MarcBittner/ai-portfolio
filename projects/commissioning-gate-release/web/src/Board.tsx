import { show } from "./days";
import type { TestState } from "./evidence";
import type { Plan } from "./plan";
import { money, percent, reason, verdict } from "./text";

const stateOf = (t: TestState) => (t.ready ? "ready" : t.gaps.length ? "gap" : "waits");
const MARK = { ready: "✓", gap: "✕", waits: "…" };
const SAY = { ready: "can run", gap: "has unproven points", waits: "waits for an earlier test" };

export function Board({ plan, picked, pick }: { plan: Plan; picked: string; pick: (id: string) => void }) {
  return (
    <section className="board" aria-label="Test gates">
      <div className="gate head" aria-hidden="true">
        <span>Gate</span><span>Reported</span><span>Tests today's evidence allows</span><span>Advice</span>
      </div>
      {plan.gates.map((g) => {
        const ready = g.judged.tests.filter((t) => t.ready).length;
        return (
          <button key={g.gate.id} className={`gate ${g.mode}`} aria-expanded={picked === g.gate.id} onClick={() => pick(g.gate.id)}>
            <span><b>{g.gate.name}</b><small>{g.gate.level} on {show(g.gate.date)}</small><span className="more">{picked === g.gate.id ? "Close" : "See why"}</span></span>
            <span className="reported">{percent(g.judged.reported)}<small>of points checked</small></span>
            <span>
              <span className="strip" role="img" aria-label={g.judged.tests.map((t) => `${t.test.id} ${SAY[stateOf(t)]}`).join(", ")}>
                {g.judged.tests.map((t) => <i key={t.test.id} className={stateOf(t)} title={`${t.test.id} ${t.test.name}: ${SAY[stateOf(t)]}`}>{MARK[stateOf(t)]}</i>)}
              </span>
              <small>{ready} of {g.judged.tests.length} can run</small>
            </span>
            <span className="advice"><b>{verdict(g)}</b><small>{reason(g)}{g.cost > 0 && ` Cost: ${money(g.cost)}.`}</small></span>
          </button>
        );
      })}
      <p className="legend"><i className="ready">✓</i> can run <i className="gap">✕</i> has unproven points <i className="waits">…</i> waits for an earlier test</p>
    </section>
  );
}
