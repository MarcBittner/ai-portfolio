import { useState } from "react";
import type { Trade, Visit } from "./api.ts";
import { count, percent } from "./words.ts";

interface Props { t: Trade; limit: number; pending: boolean; visits: Visit[]; busy: boolean; change: (visit: string, out: boolean) => void }

export function TradeBoard({ t, limit, pending, visits, busy, change }: Props) {
  const days = [...new Set(visits.map((v) => v.day))];
  return (
    <section className="trade">
      <h2>{t.trade}</h2>
      <p className="sum">{t.fill ? `${count(t.fill, "visit")} to fill` : "Nothing to fill"}{t.keep > 0 && `, ${t.keep} kept for emergencies`}</p>
      <div className="days">
        {days.map((d) => (
          <div key={d}>
            <h3>{d}</h3>
            <ul>{visits.filter((v) => v.day === d).map((v) => (
              <li key={v.visit} className={v.out ? "out" : v.by ? "taken" : "free"}>
                <span>{v.window.slice(4)} <small>{v.technician}</small></span>
                <b>{v.out ? "Technician out" : v.by || "Open"}</b>
                <button className="link" disabled={busy} onClick={() => change(v.visit, !v.out)} aria-label={`${v.technician || "Technician"} ${v.out ? "is back" : "is out"}, ${v.window}`}>{v.out ? "Tech is back" : "Tech is out"}</button>
              </li>))}</ul>
          </div>))}
      </div>
      {t.due > 0 && t.fill > 0 && !pending && <Curve t={t} limit={limit} />}
    </section>
  );
}

const W = 560, H = 190, L = 44, R = 12, T = 14, B = 30;

function Curve({ t, limit }: { t: Trade; limit: number }) {
  const [at, setAt] = useState<number | null>(null);
  const x = (n: number) => L + (n / t.due) * (W - L - R), y = (p: number) => T + (1 - p) * (H - T - B);
  const point = at === null ? null : t.curve[Math.min(at, t.curve.length - 1)];
  const move = (e: React.PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect(), n = (((e.clientX - box.left) / box.width) * W - L) / (W - L - R) * t.due;
    setAt(t.curve.reduce((best, c, i) => (Math.abs(c[0] - n) < Math.abs(t.curve[best][0] - n) ? i : best), 0));
  };
  const step = (e: React.KeyboardEvent) => {
    const by = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (by) { e.preventDefault(); setAt((a) => Math.max(0, Math.min(t.curve.length - 1, (a ?? t.curve.findIndex((c) => c[0] === t.wave)) + by))); }
  };
  const right = x(t.wave) > W * 0.55;
  return (
    <figure>
      <figcaption>Chance that more than {count(t.fill, "homeowner")} say yes, by number of texts</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} tabIndex={0} role="img" onPointerMove={move} onPointerDown={move} onPointerLeave={() => setAt(null)} onKeyDown={step} onBlur={() => setAt(null)}
        aria-label={`${t.wave} texts: ${percent(t.now.too_many)}. All ${t.due}: ${percent(t.all.too_many)}. Limit: ${percent(limit)}.`}>
        {[0, 0.5, 1].map((p) => <g key={p}><line className="grid" x1={L} x2={W - R} y1={y(p)} y2={y(p)} /><text x={L - 8} y={y(p) + 5} textAnchor="end">{p * 100}%</text></g>)}
        <line className="limit" x1={L} x2={W - R} y1={y(limit)} y2={y(limit)} />
        <polyline points={t.curve.map(([n, p]) => `${x(n)},${y(p)}`).join(" ")} />
        <circle className="end" cx={x(t.due)} cy={y(t.all.too_many)} r="4" />
        <circle cx={x(t.wave)} cy={y(t.now.too_many)} r="6" />
        <text className="mark" x={x(t.wave) + (right ? -10 : 0)} y={y(t.now.too_many) - 13} textAnchor={right ? "end" : "middle"}>{t.wave} now</text>
        <text x={W - R} y={y(limit) - 6} textAnchor="end">{percent(limit)} limit</text>
        <text x={L} y={H - 8}>0 texts</text><text x={W - R} y={H - 8} textAnchor="end">all {t.due}</text>
        {point && <g><line className="hair" x1={x(point[0])} x2={x(point[0])} y1={T} y2={H - B} /><circle className="end" cx={x(point[0])} cy={y(point[1])} r="4" /></g>}
      </svg>
      <p className="read" aria-live="polite">{point ? `${count(point[0], "text")}: ${percent(point[1])}` : t.next !== null
        ? `${count(t.wave, "text")}: ${percent(t.now.too_many)}. One more would make it ${percent(t.next)}. All ${t.due}: ${percent(t.all.too_many)}.` : `All ${t.due}: ${percent(t.all.too_many)}.`}</p>
    </figure>
  );
}
