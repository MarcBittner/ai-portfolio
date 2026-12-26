import { useLayoutEffect, useRef, useState } from "react";
import type { Report } from "./types";
import { day, money, signed, stamp } from "./view";

const H = 230;
const PAD = { top: 14, right: 12, bottom: 24, left: 52 };

function ticks(lo: number, hi: number): number[] {
  const rough = (hi - lo) / 4 || 1;
  const base = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map((k) => k * base).find((s) => s >= rough)!;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) out.push(v);
  return out;
}

export function Curve({ report }: { report: Report }) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(600);
  const [at, setAt] = useState<number | null>(null);
  useLayoutEffect(() => {
    const el = box.current!;
    const o = new ResizeObserver(() => setW(Math.max(240, el.clientWidth)));
    o.observe(el);
    return () => o.disconnect();
  }, []);

  const c = report.curve;
  const all = c.flatMap((p) => [p[1], p[2]]);
  const [lo, hi] = [Math.min(0, ...all), Math.max(1, ...all)];
  const x = (t: number) => PAD.left + ((t - c[0][0]) / (c[c.length - 1][0] - c[0][0])) * (w - PAD.left - PAD.right);
  const y = (v: number) => PAD.top + ((hi - v) / (hi - lo)) * (H - PAD.top - PAD.bottom);
  const path = (k: 1 | 2) => c.map((p, i) => `${i ? "L" : "M"}${x(p[0]).toFixed(1)} ${y(p[k]).toFixed(1)}`).join("");
  const span = c[c.length - 1][0] - c[0][0];
  const days = [0.02, 0.35, 0.68, 0.98].map((f) => c[0][0] + f * span);
  const near = at === null ? null : c[Math.min(at, c.length - 1)];

  const move = (clientX: number) => {
    const left = box.current!.getBoundingClientRect().left;
    const t = c[0][0] + ((clientX - left - PAD.left) / (w - PAD.left - PAD.right)) * span;
    setAt(c.reduce((best, p, i) => (Math.abs(p[0] - t) < Math.abs(c[best][0] - t) ? i : best), 0));
  };

  return (
    <div>
      <p className="legend">
        <span><i className="key nb" /> Notebook</span>
        <span><i className="key pt" /> Live port, replayed</span>
        <span className="soft">{near ? `${stamp(near[0])}: ${money(near[1])} and ${money(near[2])}` : "Profit after costs, summed up"}</span>
      </p>
      <div ref={box} className="curve" onPointerMove={(e) => move(e.clientX)} onPointerDown={(e) => move(e.clientX)} onPointerLeave={() => setAt(null)}>
        <svg width={w} height={H} role="img" aria-label={`Profit over time. Notebook ends at ${signed(report.notebook)}, live port at ${signed(report.port)}.`}>
          {ticks(lo, hi).map((v) => (
            <g key={v}>
              <line x1={PAD.left} x2={w - PAD.right} y1={y(v)} y2={y(v)} className={v === 0 ? "zero" : "grid"} />
              <text x={PAD.left - 8} y={y(v) + 4} textAnchor="end">{Math.abs(v) >= 1000 ? `${v / 1000}k` : v}</text>
            </g>
          ))}
          {days.map((t, i) => (
            <text key={t} x={x(t)} y={H - 6} textAnchor={i === 0 ? "start" : i === 3 ? "end" : "middle"}>{day(t)}</text>
          ))}
          <path d={path(1)} className="line nb" />
          <path d={path(2)} className="line pt" />
          {near && (
            <g>
              <line x1={x(near[0])} x2={x(near[0])} y1={PAD.top} y2={H - PAD.bottom} className="cross" />
              <circle cx={x(near[0])} cy={y(near[1])} r={4.5} className="dot nb" />
              <circle cx={x(near[0])} cy={y(near[2])} r={4.5} className="dot pt" />
            </g>
          )}
        </svg>
      </div>
    </div>
  );
}
