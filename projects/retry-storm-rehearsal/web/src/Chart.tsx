import { useEffect, useId, useRef, useState } from "react";
import { clock, n } from "./view";

export type Line = { label: string; values: number[]; color: string; dashed?: boolean; dots?: boolean };
export type Band = { from: number; to: number; label: string; tone: "fail" | "act" };

type Props = {
  title: string;
  start: number[];
  lines: Line[];
  bands?: Band[];
  limit?: { value: number; label: string };
  height?: number;
  top?: number;
};

const LEFT = 52;
const RIGHT = 12;
const HEAD = 24;
const FOOT = 24;

const short = (v: number) => v.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 1 });

function step(max: number): number {
  const raw = max / 3;
  const ten = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 5, 10].map((m) => m * ten).find((s) => s >= raw)!;
}

/** One measure over time. Each point is the mean of five seconds. */
export default function Chart({ title, start, lines, bands = [], limit, height = 190, top }: Props) {
  const [at, setAt] = useState<number | null>(null);
  const id = useId();
  // Drawn at the width it has on screen, so that text keeps its size on a phone.
  const [W, setW] = useState(760);
  const svg = useRef<SVGSVGElement>(null);
  useEffect(() => {
    const watch = new ResizeObserver(([e]) => setW(Math.max(240, Math.round(e.contentRect.width))));
    watch.observe(svg.current!);
    return () => watch.disconnect();
  }, []);
  const end = start[start.length - 1] + 5;
  const highest = Math.max(1, top ?? 0, limit?.value ?? 0, ...lines.flatMap((l) => l.values));
  const tick = step(highest);
  const max = Math.ceil((highest * 1.02) / tick) * tick;
  const x = (t: number) => LEFT + (t / end) * (W - LEFT - RIGHT);
  const y = (v: number) => HEAD + (1 - v / max) * (height - HEAD - FOOT);
  const every = [30, 60, 120, 300, 600].find((s) => (s / end) * W > 60) ?? 600;
  const path = (v: number[]) => v.map((p, i) => `${i ? "L" : "M"}${x(start[i] + 2.5).toFixed(1)} ${y(p).toFixed(1)}`).join("");
  const pick = (clientX: number, box: DOMRect) => {
    const t = (((clientX - box.left) / box.width) * W - LEFT) / (W - LEFT - RIGHT);
    setAt(Math.max(0, Math.min(start.length - 1, Math.floor(t * start.length))));
  };

  return (
    <figure className="chart">
      <figcaption>
        <b id={id}>{title}</b>
        <span className="legend">
          {lines.map((l) => (
            <span key={l.label}>
              <i className={l.dots ? "dot" : l.dashed ? "dash" : ""} style={{ color: l.color }} />
              {l.label}
              {at !== null && <b> {n(l.values[at])}</b>}
            </span>
          ))}
          {at !== null && <span className="when">at {clock(start[at])}</span>}
        </span>
      </figcaption>
      <svg
        ref={svg}
        height={height}
        viewBox={`0 0 ${W} ${height}`}
        role="img"
        aria-labelledby={id}
        onPointerMove={(e) => pick(e.clientX, e.currentTarget.getBoundingClientRect())}
        onPointerDown={(e) => pick(e.clientX, e.currentTarget.getBoundingClientRect())}
        onPointerLeave={() => setAt(null)}
      >
        {bands.map((b) => (
          <g key={b.label} className={`band ${b.tone}`}>
            <rect x={x(b.from)} y={HEAD} width={Math.max(2, x(Math.min(b.to, end)) - x(b.from))} height={height - HEAD - FOOT} />
            <text
              x={Math.min(x(b.from) + (b.tone === "act" ? 5 : 0), W - RIGHT - b.label.length * 7)}
              y={b.tone === "act" ? HEAD + 14 : HEAD - 8}
            >
              {b.label}
            </text>
          </g>
        ))}
        {Array.from({ length: Math.round(max / tick) + 1 }, (_, i) => i * tick).map((v) => (
          <g key={v} className="grid">
            <line x1={LEFT} x2={W - RIGHT} y1={y(v)} y2={y(v)} />
            <text x={LEFT - 8} y={y(v) + 4} textAnchor="end">
              {v >= 100_000 ? short(v) : n(v, 1)}
            </text>
          </g>
        ))}
        {Array.from({ length: Math.floor(end / every) + 1 }, (_, i) => i * every).map((t) => (
          <text key={t} className="time" x={x(t)} y={height - 6} textAnchor={t === 0 ? "start" : x(t) > W - 30 ? "end" : "middle"}>
            {clock(t)}
          </text>
        ))}
        {limit && (
          <g className="limit">
            <line x1={LEFT} x2={W - RIGHT} y1={y(limit.value)} y2={y(limit.value)} />
            <text x={W - RIGHT} y={y(limit.value) - 6} textAnchor="end">
              {limit.label}
            </text>
          </g>
        )}
        {lines.map((l) =>
          l.dots ? (
            l.values.map((v, i) => <circle key={`${l.label}${i}`} cx={x(start[i] + 2.5)} cy={y(v)} r="3.5" fill={l.color} className="ring" />)
          ) : (
            <path key={l.label} d={path(l.values)} stroke={l.color} strokeDasharray={l.dashed ? "5 4" : undefined} className="line" />
          ),
        )}
        {at !== null && <line className="cross" x1={x(start[at] + 2.5)} x2={x(start[at] + 2.5)} y1={HEAD} y2={height - FOOT} />}
      </svg>
    </figure>
  );
}
