import { useEffect, useRef, useState } from "react";
import type { Chart } from "./types";
import { clock, ticks } from "./view";

const H = 250, L = 52, R = 12, T = 44, B = 26;
const short = (v: number) => (Math.abs(v) >= 100 ? Math.round(v).toLocaleString("en-US") : String(+v.toPrecision(3)));

export function SignalChart({ chart: c, name }: { chart: Chart; name: string }) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  const [at, setAt] = useState<number | null>(null);
  useEffect(() => {
    const o = new ResizeObserver(([e]) => setWidth(Math.max(260, e.contentRect.width)));
    o.observe(box.current!);
    return () => o.disconnect();
  }, []);

  const n = c.groups[0]?.values.length ?? 0;
  const all = c.groups.flatMap((g) => g.values).filter((v): v is number => v !== null);
  const top = Math.max(c.threshold, ...all, 0) * 1.08 || 1;
  const x = (minute: number) => L + ((width - L - R) * (minute - c.from)) / Math.max(1, n * c.step);
  const y = (v: number) => H - B - ((H - B - T) * Math.max(0, v)) / top;
  const path = (values: (number | null)[]) => {
    let pen = false;
    return values.map((v, i) => {
      if (v === null) { pen = false; return ""; }
      const cmd = `${pen ? "L" : "M"}${x(c.from + i * c.step).toFixed(1)} ${y(v).toFixed(1)}`;
      pen = true;
      return cmd;
    }).join("");
  };
  const ring = c.alerts.find((a) => a.at >= c.start && a.at <= c.end && a.pages) ?? c.alerts.find((a) => a.at >= c.start && a.at <= c.end);
  const [worst, ...rest] = c.groups;
  const move = (e: React.PointerEvent<SVGSVGElement>) => {
    const px = e.clientX - e.currentTarget.getBoundingClientRect().left;
    setAt(Math.min(n - 1, Math.max(0, Math.round((((px - L) / (width - L - R)) * n * c.step) / c.step))));
  };
  const time = (minute: number) => clock(c.clock0, minute - c.from);
  const label = (minute: number, text: string, row: number) => {
    const left = x(minute) > width * 0.6;
    return (
      <g className="event"><line x1={x(minute)} x2={x(minute)} y1={row * 14 + 6} y2={H - B} />
        <text x={x(minute) + (left ? -5 : 5)} y={row * 14 + 13} textAnchor={left ? "end" : "start"}>{text}</text></g>
    );
  };
  const every = Math.max(1, Math.ceil((n * c.step) / (width / 80) / 15)) * 15;

  return (
    <figure className="chart" ref={box}>
      <figcaption>What {name} compared, {c.unit_hint}</figcaption>
      {rest.length > 0 && <ul className="legend"><li><i className="key worst" /> {worst.name}</li><li><i className="key other" /> {rest.map((g) => g.name).join(", ")}</li></ul>}
      <svg width={width} height={H} role="img" onPointerMove={move} onPointerLeave={() => setAt(null)}
        aria-label={`Incident from ${time(c.start)} to ${time(c.end)}, threshold ${c.op} ${c.threshold}`}>
        <rect x={x(c.start)} width={x(c.end) - x(c.start)} y={T} height={H - B - T} className="outage" />
        {ticks(top).map((v) => <g key={v} className="grid"><line x1={L} x2={width - R} y1={y(v)} y2={y(v)} /><text x={L - 6} y={y(v) + 4} textAnchor="end">{short(v)}</text></g>)}
        {Array.from({ length: Math.floor((n * c.step) / every) + 1 }, (_, i) => c.from + i * every).filter((m) => x(m) < width - 24).map((m) =>
          <text key={m} className="tick" x={x(m)} y={H - 8} textAnchor={m === c.from ? "start" : "middle"}>{time(m)}</text>)}
        <line x1={L} x2={width - R} y1={y(c.threshold)} y2={y(c.threshold)} className="limit" />
        <text className="limit-text" x={L + 4} y={y(c.threshold) - 5}>alerts {c.op} {short(c.threshold)}</text>
        {rest.map((g) => <path key={g.name} d={path(g.values)} className="line other" />)}
        {worst && <path d={path(worst.values)} className="line worst" />}
        {label(c.start, `begins ${time(c.start)}`, 0)}
        {ring && label(ring.at, `${ring.pages ? "pager rings" : "chat message only"} ${time(ring.at)}`, 1)}
        {c.reported_by !== "monitor" && label(c.reported, `${c.reported_by} reports ${time(c.reported)}`, 2)}
        {at !== null && <line className="cross" x1={x(c.from + at * c.step)} x2={x(c.from + at * c.step)} y1={T} y2={H - B} />}
      </svg>
      {at !== null && (
        <p className="tip" style={{ left: Math.min(x(c.from + at * c.step) + 8, width - 150) }}>
          <b>{time(c.from + at * c.step)}</b>{c.groups.map((g) => <span key={g.name}>{g.name}: {g.values[at] === null ? "no data" : short(g.values[at]!)}</span>)}
        </p>
      )}
      <details>
        <summary>Show as a table</summary>
        <div className="scroll"><table><thead><tr><th>Time</th>{c.groups.map((g) => <th key={g.name} className="num">{g.name}</th>)}</tr></thead>
          <tbody>{Array.from({ length: Math.ceil(n / 5) }, (_, i) => i * 5).map((i) => (
            <tr key={i}><td>{time(c.from + i * c.step)}</td>{c.groups.map((g) => <td key={g.name} className="num">{g.values[i] === null ? "no data" : short(g.values[i]!)}</td>)}</tr>
          ))}</tbody></table></div>
      </details>
    </figure>
  );
}
