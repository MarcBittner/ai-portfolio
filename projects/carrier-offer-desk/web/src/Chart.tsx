import { useState } from "react";
import type { Desk } from "./types";
import { pct, usd } from "./view";

const W = 640, H = 244, L = 58, R = 12, T = 28, B = 34;

export function Chart({ desk, offer }: { desk: Desk; offer: number | null }) {
  const [at, setAt] = useState<number | null>(null);
  const { chart_rates: xs, chart_history: past, chart_today: today } = desk;
  const lo = xs[0], hi = xs[xs.length - 1];
  const x = (v: number) => L + ((v - lo) / (hi - lo)) * (W - L - R);
  const y = (p: number) => T + (1 - p) * (H - T - B);
  const line = (ps: number[]) => ps.map((p, i) => `${i ? "L" : "M"}${x(xs[i]).toFixed(1)},${y(p).toFixed(1)}`).join("");
  const step = [50, 100, 200, 250, 500, 1000, 2000].find((s) => (hi - lo) / s <= 6) ?? 5000;
  const ticks = Array.from({ length: 7 }, (_, i) => (Math.ceil(lo / step) + i) * step).filter((t) => t <= hi);
  const hover = (e: React.PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const v = lo + (((e.clientX - box.left) / box.width) * W - L) / (W - L - R) * (hi - lo);
    setAt(Math.max(0, Math.min(xs.length - 1, Math.round(((v - lo) / (hi - lo)) * (xs.length - 1)))));
  };
  const rows = xs.map((_, i) => i).filter((i) => i % 5 === 0);
  return (
    <figure>
      <figcaption>Chance that a carrier with a truck says yes, by rate offered</figcaption>
      <ul className="legend">
        <li><i className="past" />Lane history</li>
        <li><i className="today" />With today's replies</li>
      </ul>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Chance of a yes by rate, from lane history and with today's replies"
        onPointerMove={hover} onPointerDown={hover} onPointerLeave={() => setAt(null)}>
        {[0, 0.5, 1].map((p) => <g key={p}><line className="grid" x1={L} x2={W - R} y1={y(p)} y2={y(p)} /><text x={L - 6} y={y(p) + 4} textAnchor="end">{p * 100}%</text></g>)}
        {ticks.map((t) => <text key={t} x={x(t)} y={H - 12} textAnchor="middle">{usd(t)}</text>)}
        <path className="past" d={line(past)} />
        <path className="today" d={line(today)} />
        {offer !== null && offer >= lo && offer <= hi && <g>
          <line className="offer" x1={x(offer)} x2={x(offer)} y1={T - 20} y2={H - B} />
          <text className="strong" x={x(offer) + (x(offer) > W - 130 ? -6 : 6)} y={T - 10} textAnchor={x(offer) > W - 130 ? "end" : "start"}>offer {usd(offer)}</text>
        </g>}
        {at !== null && <g>
          <line className="cross" x1={x(xs[at])} x2={x(xs[at])} y1={T} y2={H - B} />
          <circle className="past" cx={x(xs[at])} cy={y(past[at])} r="4" /><circle className="today" cx={x(xs[at])} cy={y(today[at])} r="4" />
        </g>}
      </svg>
      <p className="readout">{at === null ? "Point at the chart, or tap it, to read a rate."
        : `At ${usd(xs[at])}: ${pct(past[at])} by lane history, ${pct(today[at])} with today's replies.`}</p>
      <details><summary>Show as a table</summary>
        <div className="scroll"><table><thead><tr><th>Rate</th><th>Lane history</th><th>Today</th></tr></thead>
          <tbody>{rows.map((i) => <tr key={i}><td>{usd(xs[i])}</td><td>{pct(past[i])}</td><td>{pct(today[i])}</td></tr>)}</tbody></table></div>
      </details>
    </figure>
  );
}
