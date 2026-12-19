import { useState } from "react";

export type Pt = { hour: number; label: string; actual: number; expected: number; lo: number; hi: number; z: number };
export type Dep = { ts: number; release: string; note: string };

export function Chart({ points, deploys, unit, name }: { points: Pt[]; deploys: Dep[]; unit: string; name: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const W = 720, H = 230, L = 44, R = 12, T = 12, B = 28;
  const ok = points.filter((p) => !Number.isNaN(p.expected));
  if (!ok.length) return <div className="empty">No data in this window.</div>;
  const max = Math.max(1, ...points.map((p) => Math.max(p.actual, Number.isNaN(p.hi) ? 0 : p.hi))) * 1.08;
  const x = (i: number) => L + (i / Math.max(1, points.length - 1)) * (W - L - R);
  const y = (v: number) => T + (1 - v / max) * (H - T - B);
  const line = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.actual).toFixed(1)}`).join("");
  const bandPts = points.map((p, i) => ({ i, p })).filter((o) => !Number.isNaN(o.p.hi));
  const band = bandPts.length ? bandPts.map((o, k) => `${k ? "L" : "M"}${x(o.i).toFixed(1)},${y(o.p.hi).toFixed(1)}`).join("") + bandPts.slice().reverse().map((o) => `L${x(o.i).toFixed(1)},${y(o.p.lo).toFixed(1)}`).join("") + "Z" : "";
  const exp = bandPts.map((o, k) => `${k ? "L" : "M"}${x(o.i).toFixed(1)},${y(o.p.expected).toFixed(1)}`).join("");
  const ticks = [0, 0.5, 1].map((f) => f * max);
  const first = points[0].hour;
  const last = points[points.length - 1].hour;
  const span = last - first || 1;
  const hp = hover === null ? points[points.length - 1] : points[hover];
  const flagged = (p: Pt) => Math.abs(p.z) >= 4;
  const move = (clientX: number, el: SVGSVGElement) => {
    const r = el.getBoundingClientRect();
    const f = ((clientX - r.left) / r.width) * W;
    setHover(Math.max(0, Math.min(points.length - 1, Math.round(((f - L) / (W - L - R)) * (points.length - 1)))));
  };
  return (
    <figure className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${name} per hour with its expected range`} onMouseMove={(e) => move(e.clientX, e.currentTarget)} onMouseLeave={() => setHover(null)} onTouchStart={(e) => move(e.touches[0].clientX, e.currentTarget)}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} className="grid" />
            <text x={L - 6} y={y(t) + 4} textAnchor="end" className="axis">{Math.round(t * 10) / 10}{unit}</text>
          </g>
        ))}
        {band && <path d={band} className="band" />}
        {exp && <path d={exp} className="expected" fill="none" />}
        {deploys.filter((d) => d.ts >= first && d.ts <= last).map((d) => {
          const dx = L + ((d.ts - first) / span) * (W - L - R);
          return (
            <g key={d.ts}>
              <line x1={dx} x2={dx} y1={T} y2={H - B} className="deploy" />
              <text x={dx + 4} y={T + 10} className="axis deploy-t">deploy {d.release}</text>
            </g>
          );
        })}
        <path d={line} className="actual" fill="none" />
        {points.map((p, i) => flagged(p) && <circle key={p.hour} cx={x(i)} cy={y(p.actual)} r={3.2} className="flag" />)}
        {points.map((p, i) => (i % 12 === 0 ? <text key={`x${p.hour}`} x={x(i)} y={H - 8} textAnchor="middle" className="axis">{p.label}</text> : null))}
        {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} className="cursor" />}
      </svg>
      <figcaption className="readout">
        <b>{hp.label} UTC</b>: {name} <b>{Math.round(hp.actual * 10) / 10}{unit}</b>
        {Number.isNaN(hp.expected) ? "" : <> vs expected {Math.round(hp.expected * 10) / 10}{unit} (normal range {Math.round(hp.lo * 10) / 10} to {Math.round(hp.hi * 10) / 10}{unit}, z {hp.z.toFixed(1)})</>}
        {flagged(hp) && <span className="pill bad">outside its normal range</span>}
      </figcaption>
    </figure>
  );
}
