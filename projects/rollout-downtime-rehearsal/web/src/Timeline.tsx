import { useEffect, useMemo, useRef, useState } from "react";
import type { Phase, Rehearsal } from "./types";
import { CAUSES, count, deafTime, failing, phaseAt, segments, ticks } from "./view";

const LEFT = 58;
const RIGHT = 12;
const TOP = 14;
const PLOT = 170;
const LANE = 13;
const START = -10;

const PHASES: Record<Phase, string> = {
  starting: "scheduling, pulling image",
  booting: "booting",
  waiting: "up, waiting for the probe",
  warming: "warming up, no traffic",
  cold: "in service but cold",
  serving: "new version in service",
  stopping: "shutting down",
  crashed: "crashed, waiting to restart",
};

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(800);
  useEffect(() => {
    const watch = new ResizeObserver(([entry]) => setWidth(Math.max(280, entry.contentRect.width)));
    watch.observe(ref.current!);
    return () => watch.disconnect();
  }, []);
  return [ref, width] as const;
}

export function Timeline({ data }: { data: Rehearsal }) {
  const [ref, width] = useWidth();
  const [at, setAt] = useState<number | null>(null);
  const { seconds, pods, events } = data.result;
  const end = seconds[seconds.length - 1].t + 1;
  const top = Math.max(data.rps, ...seconds.map((s) => s.capacity), 1) * 1.12;
  const x = (t: number) => LEFT + ((t - START) / (end - START)) * (width - LEFT - RIGHT);
  const y = (v: number) => TOP + PLOT - (v / top) * PLOT;
  const lanesTop = TOP + PLOT + 34;
  const old = pods.filter((p) => p.version === "old" && p.spans[0].from < 0);
  const later = pods.filter((p) => !old.includes(p));
  const lanes = [...old, ...later];
  const height = lanesTop + lanes.length * LANE + 12;

  const shapes = useMemo(() => {
    const step = (value: (s: (typeof seconds)[number]) => number) =>
      seconds.map((s, i) => `${i ? "L" : "M"}${x(s.t).toFixed(1)},${y(value(s)).toFixed(1)}H${x(s.t + 1).toFixed(1)}`).join("");
    const capacity = step((s) => s.capacity);
    const floor = `V${y(0)}H${x(START)}Z`;
    return { capacity, area: capacity + floor, failing: step(failing) + floor };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, width]);

  const shown = at === null ? null : seconds[Math.min(seconds.length - 1, at - START)];
  const move = (event: React.PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const t = Math.floor(START + ((event.clientX - box.left - LEFT) / (width - LEFT - RIGHT)) * (end - START));
    setAt(t < START || t >= end ? null : t);
  };
  const used = new Set(pods.flatMap((p) => segments(p, START).map((s) => s.phase)));

  return (
    <div ref={ref} className="timeline">
      <p className="legend">
        <span><i className="key capacity" />capacity in service</span>
        <span><i className="key arriving" />requests arriving, {count(data.rps)}/s</span>
        <span><i className="key failing" />requests failing</span>
      </p>
      <svg width={width} height={height} onPointerMove={move} onPointerDown={move} onPointerLeave={() => setAt(null)}
        role="img" aria-label={`Capacity, traffic and every pod, second by second. ${data.verdict.reason}`}>
        {ticks(top, 4).map((v) => (
          <g key={v}>
            <line x1={LEFT} x2={width - RIGHT} y1={y(v)} y2={y(v)} className={v ? "grid" : "axis"} />
            <text x={LEFT - 6} y={y(v) + 4} className="tick" textAnchor="end">{count(v)}</text>
          </g>
        ))}
        <path d={shapes.area} className="capacity-area" />
        <path d={shapes.capacity} className="capacity-line" />
        <path d={shapes.failing} className="failing-area" />
        <line x1={x(START)} x2={x(end)} y1={y(data.rps)} y2={y(data.rps)} className="arriving-line" />
        <line x1={x(0)} x2={x(0)} y1={TOP} y2={height} className="sync" />
        {ticks(end, width < 600 ? 4 : 8).map((t) => (
          <text key={t} x={x(t)} y={TOP + PLOT + 17} className="tick" textAnchor="middle">{t} s</text>
        ))}
        <text x={x(0) + 4} y={TOP - 3} className="tick">sync</text>
        {lanes.map((pod, row) => {
          const line = lanesTop + row * LANE;
          return (
            <g key={pod.number}>
              {(row === 0 || row === old.length) && (
                <text x={0} y={line + 10} className="tick">{row === 0 && old.length ? "old pods" : "new pods"}</text>
              )}
              {segments(pod, START).map((s) => (
                <rect key={s.from} x={x(s.from)} width={Math.max(1, x(s.to) - x(s.from) - 1)} y={line} height={LANE - 3}
                  className={`${s.phase} ${pod.version}`} />
              ))}
              {deafTime(pod, START, end).map((s) => (
                <rect key={`d${s.from}`} x={x(s.from)} width={Math.max(2, x(s.to) - x(s.from))} y={line} height={LANE - 3} className="deaf" />
              ))}
            </g>
          );
        })}
        {shown && <line x1={x(shown.t + 0.5)} x2={x(shown.t + 0.5)} y1={TOP} y2={height} className="cross" />}
      </svg>
      <p className="legend">
        {(Object.keys(PHASES) as Phase[]).filter((p) => used.has(p)).map((p) => (
          <span key={p}><i className={`key ${p} new`} />{PHASES[p]}</span>
        ))}
        {old.length > 0 && <span><i className="key serving old" />old version in service</span>}
        {pods.some((p) => deafTime(p, START, end).length) && <span><i className="key deaf" />gets traffic, nobody listening</span>}
      </p>
      <p className="readout" aria-live="off">
        {shown
          ? <><b>{shown.t} s</b> {count(shown.capacity)}/s in service, {count(failing(shown))}/s failing
              {Object.entries(shown.lost).map(([cause, n]) => ` · ${count(n)} ${CAUSES[cause] ?? cause}`)}
              {` · ${pods.filter((p) => ["serving", "cold"].includes(phaseAt(p, shown.t) ?? "")).length} pods ready`}</>
          : "Point at the chart, or tap it, to read one second."}
      </p>
      <p className="hint small-print">A simulation. Traffic is even within the hour, and what a pod cannot serve at once counts as failed.</p>
      <ol className="events">
        {events.map((e, i) => (
          <li key={i} className={e.kind}><span>{e.t} s</span>{e.text}</li>
        ))}
      </ol>
    </div>
  );
}
