import { useEffect, useRef, useState } from "react";
import type { Outcome, Point } from "./types";
import { compact, full, nearest, ticks } from "./view";

const SERIES = [
  { key: "onDevices", name: "Waiting on devices", color: "var(--s-device)" },
  { key: "inQueue", name: "Waiting in the queue", color: "var(--s-queue)" },
  { key: "gone", name: "Lost or parked", color: "var(--s-gone)" },
] as const;

const HEIGHT = 250;
const PAD = { left: 46, right: 12, top: 24, bottom: 34 };

export function Chart({ outcome }: { outcome: Outcome }) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);
  const [at, setAt] = useState<number | null>(null);
  useEffect(() => {
    const el = box.current!;
    const watch = new ResizeObserver(() => setWidth(Math.max(260, el.clientWidth)));
    watch.observe(el);
    return () => watch.disconnect();
  }, []);
  useEffect(() => setAt(null), [outcome]);

  const { points, endS, outageStartS, outageEndS } = outcome.result;
  const outage = outageEndS > outageStartS;
  const yTicks = ticks(Math.max(...points.map((p) => Math.max(p.onDevices, p.inQueue, p.gone))));
  const top = yTicks[yTicks.length - 1];
  const x = (s: number) => PAD.left + (s / endS) * (width - PAD.left - PAD.right);
  const y = (v: number) => HEIGHT - PAD.bottom - (v / top) * (HEIGHT - PAD.top - PAD.bottom);
  const zero = outage ? outageStartS : 0;
  const minute = (s: number) => Math.round((s - zero) / 60);
  const xStep = ticks(endS / 60, width < 480 ? 4 : 7)[1] * 60;
  const xTicks: number[] = [];
  for (let s = zero; s <= endS; s += xStep) xTicks.push(s);
  const line = (key: keyof Point) => points.map((p, i) => `${i ? "L" : "M"}${x(p.second).toFixed(1)} ${y(p[key]).toFixed(1)}`).join("");
  const hover = at === null ? null : points[Math.min(at, points.length - 1)];

  const point = (clientX: number) => {
    const left = box.current!.getBoundingClientRect().left;
    setAt(nearest(points, ((clientX - left - PAD.left) / (width - PAD.left - PAD.right)) * endS));
  };
  const key = (e: React.KeyboardEvent) => {
    const move = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!move) return;
    e.preventDefault();
    setAt((v) => Math.min(points.length - 1, Math.max(0, (v ?? 0) + move)));
  };

  return (
    <div>
      <ul className="legend">
        {SERIES.map((s) => <li key={s.key}><i style={{ background: s.color }} />{s.name}</li>)}
      </ul>
      <div className="chart" ref={box}>
        <svg width={width} height={HEIGHT} role="img" tabIndex={0} onKeyDown={key}
          aria-label={`Readings waiting and lost over time. ${outcome.text}`}
          onPointerMove={(e) => point(e.clientX)} onPointerDown={(e) => point(e.clientX)} onPointerLeave={() => setAt(null)}>
          {outage && <>
            <rect className="outage" x={x(outageStartS)} width={x(outageEndS) - x(outageStartS)} y={PAD.top} height={HEIGHT - PAD.top - PAD.bottom} />
            <text className="outage-label" x={x(outageStartS)} y={PAD.top - 8}>Outage, {Math.round((outageEndS - outageStartS) / 60)} min</text>
          </>}
          {yTicks.map((t) => <g key={t}>
            <line className={t === 0 ? "base" : "grid"} x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} />
            <text className="tick" x={PAD.left - 6} y={y(t) + 4} textAnchor="end">{compact(t)}</text>
          </g>)}
          {xTicks.map((t) => <text className="tick" key={t} x={x(t)} y={HEIGHT - PAD.bottom + 16} textAnchor="middle">{minute(t)}</text>)}
          <text className="tick" x={width - PAD.right} y={HEIGHT - 3} textAnchor="end">
            {outage ? "minutes since the outage began" : "minutes"}
          </text>
          {SERIES.map((s) => <path key={s.key} d={line(s.key)} stroke={s.color} className="series" />)}
          {hover && <>
            <line className="cross" x1={x(hover.second)} x2={x(hover.second)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />
            {SERIES.map((s) => <circle key={s.key} cx={x(hover.second)} cy={y(hover[s.key])} r={4} fill={s.color} className="dot" />)}
          </>}
        </svg>
        {hover && (
          <div className="tip" style={{ left: Math.min(Math.max(0, x(hover.second) - 90), Math.max(0, width - 200)) }}>
            <span>Minute {minute(hover.second)}</span>
            {SERIES.map((s) => <div key={s.key}><i style={{ background: s.color }} /><b>{full(hover[s.key])}</b> {s.name.toLowerCase()}</div>)}
          </div>
        )}
      </div>
      <details>
        <summary>Show the numbers</summary>
        <div className="scroll short">
          <table>
            <thead><tr><th>Minute</th>{SERIES.map((s) => <th key={s.key} className="num">{s.name}</th>)}</tr></thead>
            <tbody>
              {points.filter((_, i) => i % 8 === 0 || i === points.length - 1).map((p) => (
                <tr key={p.second}><td>{minute(p.second)}</td>{SERIES.map((s) => <td key={s.key} className="num">{full(p[s.key])}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
