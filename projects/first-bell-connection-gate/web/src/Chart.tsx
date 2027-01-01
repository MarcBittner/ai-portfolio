import { useEffect, useState } from "react";
import type { Replay } from "./types";
import { clock, colour, minutes, niceTop, num, short, stack } from "./view";

const LEFT = 46, RIGHT = 20;

/** A phone gets a narrower drawing instead of a shrunken one, so its labels stay readable. */
function useWidth(): number {
  const query = "(max-width: 620px)";
  const [narrow, setNarrow] = useState(() => matchMedia(query).matches);
  useEffect(() => {
    const m = matchMedia(query), on = () => setNarrow(m.matches);
    m.addEventListener("change", on);
    return () => m.removeEventListener("change", on);
  }, []);
  return narrow ? 380 : 820;
}

interface Mark { at: string; text: string }

/** Connections above, unanswered requests below, on one time axis. */
export function Morning({ replay, marks = [] }: { replay: Replay; marks?: Mark[] }) {
  const [hover, setHover] = useState<number | null>(null);
  const W = useWidth();
  const count = replay.times.length;
  const names = Object.keys(replay.used);
  const missing = Object.entries(replay.services)
    .filter(([, t]) => t.worst)
    .map(([name, t]) => [name, t.offered.map((v, i) => Math.max(0, v - t.served[i]))] as const);
  const lines = marks.length ? marks : replay.first_refused ? [{ at: replay.first_refused, text: "no connection left" }] : [];

  const step = (e: React.PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const x = ((e.clientX - box.left) / box.width) * W;
    setHover(Math.max(0, Math.min(count - 1, Math.round(((x - LEFT) / (W - LEFT - RIGHT)) * (count - 1)))));
  };
  const on = { onPointerMove: step, onPointerDown: step, onPointerLeave: () => setHover(null) };
  const i = hover;

  return (
    <div className="chart">
      <ul className="legend">
        {names.map((n) => <li key={n}><i style={{ background: colour(n) }} />{n}</li>)}
        {replay.refused.some((v) => v > 0) && <li><i className="hatch" />asked for, not there</li>}
      </ul>
      <h4>Database connections</h4>
      <Plot height={250} layers={names.map((n) => [n, replay.used[n]])} over={replay.refused} limit={replay.usable}
        times={replay.times} marks={lines} hover={hover} on={on} label="Database connections over the morning" />
      <h4>Requests a second with no answer</h4>
      {missing.length
        ? <Plot height={130} layers={missing.map(([n, v]) => [n, v])} times={replay.times} marks={lines} hover={hover} on={on}
            label="Requests a second with no answer" />
        : <p className="quiet">None. Every request is answered.</p>}
      <p className="reading" aria-hidden={i === null}>
        {i === null ? "Point at the chart, or tap it, to read one moment." : <>
          <b>{replay.times[i]}</b>
          {names.map((n) => <span key={n}><i style={{ background: colour(n) }} />{n} {num(replay.used[n][i])}</span>)}
          <span>refused {num(replay.refused[i])}</span>
          {missing.map(([n, v]) => <span key={n}>{n}: {num(Math.round(v[i]))}/s with no answer</span>)}
        </>}
      </p>
      <details>
        <summary>Show these numbers as a table</summary>
        <div className="scroll">
          <table>
            <thead><tr><th>Time</th>{names.map((n) => <th key={n} className="n">{n}</th>)}<th className="n">Refused</th>
              {Object.keys(replay.services).map((n) => <th key={n} className="n">{n} pods with a connection</th>)}</tr></thead>
            <tbody>
              {replay.times.map((t, k) => k % 20 === 0 && (
                <tr key={t}><td>{short(t)}</td>{names.map((n) => <td key={n} className="n">{replay.used[n][k]}</td>)}
                  <td className="n">{replay.refused[k]}</td>
                  {Object.entries(replay.services).map(([n, s]) => <td key={n} className="n">{s.ready[k]} of {s.pods[k]}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}

interface PlotProps {
  height: number; layers: (readonly [string, number[]])[]; over?: number[]; limit?: number[]; times: string[];
  marks: Mark[]; hover: number | null; label: string;
  on: Pick<React.SVGProps<SVGSVGElement>, "onPointerMove" | "onPointerDown" | "onPointerLeave">;
}

function Plot({ height, layers, over, limit, times, marks, hover, on, label }: PlotProps) {
  const W = useWidth();
  const tops = stack(over ? [...layers.map((l) => l[1]), over] : layers.map((l) => l[1]));
  const last = tops[tops.length - 1] ?? [];
  const { top, step } = niceTop(Math.max(...last, ...(limit ?? [0])));
  const bottom = height - 22;
  const from = minutes(times[0]), to = minutes(times[times.length - 1]);
  const x = (i: number) => LEFT + (i / (times.length - 1)) * (W - LEFT - RIGHT);
  const xm = (t: string) => LEFT + ((minutes(t) - from) / (to - from)) * (W - LEFT - RIGHT);
  const y = (v: number) => bottom - (v / top) * (bottom - 10);
  const area = (k: number) => {
    const upper = tops[k].map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`);
    const lower = tops[k].map((_, i) => `${x(i).toFixed(1)},${y(k ? tops[k - 1][i] : 0).toFixed(1)}`).reverse();
    return `M${upper.join("L")}L${lower.join("L")}Z`;
  };
  const gap = [15, 30, 60, 120].find((g) => (to - from) / g <= W / 100) ?? 120;
  const ticks: number[] = [];
  for (let m = Math.ceil(from / gap) * gap; m <= to; m += gap) ticks.push(m);

  return (
    <svg viewBox={`0 0 ${W} ${height}`} role="img" aria-label={label} {...on}>
      <defs>
        <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="6" height="6" fill="var(--bad-soft)" /><rect width="2" height="6" fill="var(--bad)" />
        </pattern>
      </defs>
      {Array.from({ length: Math.round(top / step) + 1 }, (_, k) => k * step).map((v) => (
        <g key={v}><line x1={LEFT} x2={W - RIGHT} y1={y(v)} y2={y(v)} className="grid" />
          <text x={LEFT - 8} y={y(v) + 4} textAnchor="end">{num(v)}</text></g>
      ))}
      {ticks.map((m) => <text key={m} x={xm(clock(m))} y={height - 5} textAnchor="middle">{clock(m)}</text>)}
      {layers.map(([n], k) => <path key={n} d={area(k)} fill={colour(n)} stroke="var(--card)" strokeWidth="1.5" />)}
      {over && <path d={area(layers.length)} fill="url(#hatch)" />}
      {limit && <>
        <path d={`M${limit.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("L")}`} className="limit" />
        <text x={LEFT + 6} y={y(limit[0]) - 6} className="strong">{num(limit[0])} the services may use</text>
      </>}
      {marks.map((m, k) => {
        const right = k % 2 === 1 || xm(m.at) - LEFT < (m.text.length + 6) * 7; // no room left of the line on a phone
        return <g key={m.at + m.text}><line x1={xm(m.at)} x2={xm(m.at)} y1={10} y2={bottom} className="mark" />
          {limit && <text x={xm(m.at) + (right ? 5 : -5)} y={22 + (k >> 1) * 15} textAnchor={right ? "start" : "end"} className="strong">{short(m.at)} {m.text}</text>}</g>;
      })}
      {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={10} y2={bottom} className="cross" />}
    </svg>
  );
}
