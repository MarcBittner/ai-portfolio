import type { Result } from "./core/run";
import { clock } from "./core/time";
import type { Setup } from "./core/types";

const W = 560, H = 190, L = 30, R = 8, T = 16, B = 24;

/** Open calls over time against the account limit. */
export function Load({ title, result, setup, until }: { title: string; result: Result; setup: Setup; until: number }) {
  const top = Math.max(setup.limit * 1.15, 1), from = setup.start;
  const x = (t: number) => L + ((Math.min(t, until) - from) / Math.max(1, until - from)) * (W - L - R);
  const y = (n: number) => H - B - (n / top) * (H - T - B);
  const pts = result.load.filter((p) => p.t <= Math.min(until, result.end));
  const step = (f: (p: Result["load"][number]) => number) => pts.map((p, i) => `${i ? `H${x(p.t).toFixed(1)}` : `M${x(p.t).toFixed(1)}`}${i ? "V" : ","}${y(f(p)).toFixed(1)}`).join("");
  const last = pts.length ? x(pts[pts.length - 1].t) : L;
  const area = (f: (p: Result["load"][number]) => number) => (pts.length ? `${step(f)}V${y(0)}H${x(pts[0].t)}Z` : "");
  const span = until - from, every = span > 7200 ? 3600 : span > 2400 ? 600 : 300;
  const ticks = []; for (let t = Math.ceil(from / every) * every; t <= until; t += every) ticks.push(t);
  const cut = setup.cutoff > from && setup.cutoff < until;
  return (
    <figure>
      <figcaption>{title}</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${title}. Calls open in NetSuite from ${clock(from)} to ${clock(result.end)}, limit ${setup.limit}.`}>
        <path d={area((p) => p.others + p.ours)} className="ours" />
        <path d={area((p) => p.others)} className="others" />
        {ticks.map((t) => <g key={t}><line x1={x(t)} x2={x(t)} y1={H - B} y2={H - B + 4} className="axis" /><text x={x(t)} y={H - 6} textAnchor="middle">{clock(t)}</text></g>)}
        <line x1={L} x2={W - R} y1={H - B} y2={H - B} className="axis" />
        <line x1={L} x2={W - R} y1={y(setup.limit)} y2={y(setup.limit)} className="limit" />
        <text x={L - 5} y={y(setup.limit) + 4} textAnchor="end">{setup.limit}</text><text x={L - 5} y={H - B + 4} textAnchor="end">0</text>
        {cut && <><line x1={x(setup.cutoff)} x2={x(setup.cutoff)} y1={T - 4} y2={H - B} className="cutoff" />
          <text x={x(setup.cutoff) + (x(setup.cutoff) > W - 90 ? -4 : 4)} y={T - 5} textAnchor={x(setup.cutoff) > W - 90 ? "end" : "start"}>Cut-off {clock(setup.cutoff)}</text></>}
        <line x1={last} x2={last} y1={y(setup.limit)} y2={H - B} className="over" />
      </svg>
    </figure>
  );
}
