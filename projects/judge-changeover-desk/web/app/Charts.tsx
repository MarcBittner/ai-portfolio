"use client";
import { useLayoutEffect, useRef, useState } from "react";
import type { Detail, Point } from "./lib";

function useWidth(): [React.RefObject<HTMLDivElement | null>, number] {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  useLayoutEffect(() => {
    const el = box.current!;
    const measure = () => setWidth(Math.max(260, el.clientWidth));
    measure();
    const seen = new ResizeObserver(measure);
    seen.observe(el);
    return () => seen.disconnect();
  }, []);
  return [box, width];
}

const path = (points: [number, number][]) => points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join("");

export function Trend({ points, start, bridged }: { points: Point[]; start: number; bridged: boolean }) {
  const [box, width] = useWidth();
  const [at, setAt] = useState<number | null>(null);
  const H = 210, L = 30, R = 12, T = 12, B = 24;
  const values = points.flatMap((p) => [p.v3, p.v4, p.bridged]).filter((v): v is number => v !== null);
  const low = Math.max(0, Math.floor((Math.min(...values) - 3) / 10) * 10), high = Math.min(100, Math.ceil((Math.max(...values) + 3) / 10) * 10);
  const first = points[0].week, last = points[points.length - 1].week;
  const x = (w: number) => L + ((w - first) / Math.max(1, last - first)) * (width - L - R);
  const y = (v: number) => T + ((high - v) / (high - low || 1)) * (H - T - B);
  const of = (key: "v3" | "v4" | "bridged") => points.filter((p) => p[key] !== null).map((p) => [x(p.week), y(p[key]!)] as [number, number]);
  const ticks = [];
  for (let v = low; v <= high; v += 10) ticks.push(v);
  const old = of("v3"), lineage = bridged ? of("bridged") : [];
  const near = at === null ? null : points[at];
  const every = Math.ceil((last - first + 1) / (width < 420 ? 7 : 14));
  return (
    <figure>
      <div className="legend">
        <span><i className="k3" />Judge v3</span><span><i className="k4" />Judge v4 as it comes</span>
        {bridged && <span><i className="kb" />v4 put back on v3’s scale</span>}
      </div>
      <div ref={box} className="plot">
        <svg width={width} height={H} role="img" aria-label={`Average score per week. Weeks ${start} and later were scored by v4.`}
          onPointerMove={(e) => {
            const px = e.clientX - e.currentTarget.getBoundingClientRect().left;
            setAt(points.reduce((best, p, i) => (Math.abs(x(p.week) - px) < Math.abs(x(points[best].week) - px) ? i : best), 0));
          }} onPointerLeave={() => setAt(null)}>
          <rect x={x(start - 0.5)} y={T} width={Math.max(0, width - R - x(start - 0.5))} height={H - T - B} className="held" />
          <text x={x(start - 0.5) - 6} y={T + 12} textAnchor="end" className="tick">held from week {start} →</text>
          {ticks.map((v) => <g key={v}><line x1={L} x2={width - R} y1={y(v)} y2={y(v)} className="grid" /><text x={L - 6} y={y(v) + 4} textAnchor="end" className="tick">{v}</text></g>)}
          {points.filter((p) => (p.week - first) % every === 0).map((p) => <text key={p.week} x={x(p.week)} y={H - 6} textAnchor="middle" className="tick">{p.week}</text>)}
          {near && <line x1={x(near.week)} x2={x(near.week)} y1={T} y2={H - B} className="cross" />}
          <path d={path(of("v4"))} className="l4" />
          <path d={path(old)} className="l3" />
          {lineage.length > 0 && old.length > 0 && <path d={path([old[old.length - 1], ...lineage])} className="lb" />}
          {of("v4").map(([a, b]) => <circle key={a} cx={a} cy={b} r={4} className="d4" />)}
          {old.map(([a, b]) => <circle key={a} cx={a} cy={b} r={3} className="d3" />)}
          {lineage.map(([a, b]) => <circle key={a} cx={a} cy={b} r={4} className="db" />)}
        </svg>
      </div>
      <figcaption>{near
        ? <>Week {near.week}: {near.v3 !== null && <>v3 <b>{near.v3}</b> </>}{near.v4 !== null && <>v4 <b>{near.v4}</b> </>}{bridged && near.bridged !== null && <>back on v3’s scale <b>{near.bridged}</b></>}</>
        : "Average score per week, 0 to 100. Point at a week or tap it for its numbers."}</figcaption>
    </figure>
  );
}

export function Pairs({ detail, line }: { detail: Detail; line: { a: number; b: number } | null }) {
  const [box, full] = useWidth();
  const width = Math.min(full, 340), H = 250, L = 32, R = 14, T = 8, B = 34;
  const all = detail.pairs.flat();
  const low = Math.max(0, Math.floor(Math.min(...all) / 10) * 10), high = Math.min(100, Math.ceil(Math.max(...all) / 10) * 10);
  const x = (v: number) => L + ((v - low) / (high - low || 1)) * (width - L - R);
  const y = (v: number) => T + ((high - v) / (high - low || 1)) * (H - T - B);
  const ends = line && [low, high].map((v) => [v, line.a + line.b * v] as const);
  const id = "clip";
  const ticks = [];
  for (let v = low; v <= high; v += 20) ticks.push(v);
  return (
    <figure>
      <div className="legend"><span><i className="dot" />One session, scored by both</span><span><i className="ks" />Same score</span>{line && <span><i className="kb" />Best straight line</span>}</div>
      <div ref={box} className="plot">
        <svg width={width} height={H} role="img" aria-label="Sessions scored by both judges, v4 across and v3 up">
          <clipPath id={id}><rect x={L} y={T} width={width - L - R} height={H - T - B} /></clipPath>
          {ticks.map((v) => <g key={v}><line x1={L} x2={width - R} y1={y(v)} y2={y(v)} className="grid" />
            <text x={L - 5} y={y(v) + 4} textAnchor="end" className="tick">{v}</text><text x={x(v)} y={H - B + 14} textAnchor="middle" className="tick">{v}</text></g>)}
          <text x={(L + width - R) / 2} y={H - 4} textAnchor="middle" className="tick">v4 score</text>
          <text x={L + 4} y={T + 10} className="tick">v3 score ↑</text>
          <g clipPath={`url(#${id})`}>
            <line x1={x(low)} y1={y(low)} x2={x(high)} y2={y(high)} className="same" />
            {detail.pairs.map(([a, b], i) => <circle key={i} cx={x(a)} cy={y(b)} r={4} className="pair"><title>{`v4 ${a}, v3 ${b}`}</title></circle>)}
            {ends && <line x1={x(ends[0][0])} y1={y(ends[0][1])} x2={x(ends[1][0])} y2={y(ends[1][1])} className="lb" />}
          </g>
        </svg>
      </div>
    </figure>
  );
}
