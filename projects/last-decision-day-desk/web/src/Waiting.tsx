import { useMemo, useState } from "react";
import { waiting } from "./engine";
import { at, money, type State } from "./view";

const DAYS = 14;

/** One bar per working day: the bill if nothing is decided before that day. */
export function Waiting({ state }: { state: State }) {
  const costs = useMemo(() => waiting(state.plan, state.events, state.today, DAYS), [state]);
  const [picked, setPicked] = useState<number | null>(null);
  const top = Math.max(...costs, 1);
  const jump = costs.reduce((b, c, i) => (i && c - costs[i - 1] > (b ? costs[b] - costs[b - 1] : 0) ? i : b), 0);
  const d = Math.min(picked ?? jump, DAYS);
  const more = costs[d] - costs[0];
  return (
    <section className="waiting">
      <h2>What waiting costs</h2>
      <p>The delays, plus the price of the decisions still worth taking, if nothing is decided before that day. Marked: the biggest jump.</p>
      {costs[0] === costs[DAYS] ? <p><b>Waiting changes nothing now.</b> The bill stays at {money(costs[0])}.</p> : (
        <>
          <p className="readout" aria-live="polite"><b>{at(state, state.today + d)}: {money(costs[d])}</b> {more > 0 ? `${money(more)} more than today.` : "The same as today."}</p>
          <div className="bars" onMouseLeave={() => setPicked(null)}>
            {costs.map((c, i) => (
              <button key={i} aria-label={`${at(state, state.today + i)}: ${money(c)}`} className={i === d ? "on" : ""}
                onMouseEnter={() => setPicked(i)} onFocus={() => setPicked(i)} onClick={() => setPicked(i)}>
                <i style={{ height: `${(100 * c) / top}%` }} />
              </button>
            ))}
          </div>
          <div className="axis"><span>{at(state, state.today)}</span><span>{at(state, state.today + 7)}</span><span>{at(state, state.today + DAYS)}</span></div>
        </>
      )}
    </section>
  );
}
