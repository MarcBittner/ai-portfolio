import type { Night, RouteStep, Step } from "./api";
import { minutes } from "./store";

/** One row for each stop: the pale bar is the customer's window, the mark is when the van is there. */
export function Timeline({ night, vans }: { night: Night; vans: Record<string, (Step | RouteStep)[]> }) {
  const from = Math.floor(minutes(night.leaves) / 60) * 60;
  const to = Math.ceil(minutes(night.ends) / 60) * 60;
  const x = (m: number) => `${(100 * (Math.min(Math.max(m, from), to) - from)) / (to - from)}%`;
  const hours = Array.from({ length: (to - from) / 60 + 1 }, (_, i) => from + i * 60);
  const order = new Map(night.orders.map((o) => [o.code, o]));
  return (
    <div className="timeline">
      {Object.entries(vans).map(([van, steps]) => (
        <div key={van} className="van">
          <h4>{van}</h4>
          <div className="axis" aria-hidden="true"><span /><div>{hours.map((h) => <i key={h} style={{ left: x(h) }}>{h / 60}</i>)}</div></div>
          <ol>
            {steps.map((s, i) => {
              const o = order.get(s.order);
              const state = "state" in s ? s.state : "open";
              return (
                <li key={i} className={`${s.kind} ${state}${o?.late ? " late" : ""}`}>
                  <span className="name">{o ? <><b>{o.code}</b> {o.customer}</> : <b>{i ? "Back at the hub" : "Load at the hub"}</b>}</span>
                  <div className="track">
                    {o && <span className="window" style={{ left: x(minutes(o.from)), width: `calc(${x(minutes(o.to))} - ${x(minutes(o.from))})` }} />}
                    <span className={`at${s.at > from + (to - from) * 0.7 ? " flip" : ""}`} style={{ left: x(s.at) }}><em>{s.clock}{s.part ? ", part" : ""}{state === "done" ? ", done" : state === "skipped" ? ", skip" : ""}</em></span>
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      ))}
    </div>
  );
}
