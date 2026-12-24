import { addWorkdays, show, workdays } from "./dates";
import type { Bar } from "./engine";
import type { Plan } from "./types";
import { plural } from "./view";

const KINDS = { proper: "Proper way", quick: "Shortcut", hand: "By hand", payback: "Shortcut replaced" } as const;

export function Timeline({ plan, bars }: { plan: Plan; bars: Bar[] }) {
  const H = workdays(plan.from, plan.until);
  const at = (d: number) => `${(d / H) * 100}%`;
  const weeks = Array.from({ length: Math.ceil(H / 5) }, (_, i) => i * 5);
  const flags = new Map<number, string[]>();
  for (const p of plan.promises)
    for (const d of new Set([p.date, ...p.needs.flatMap((n) => n.by ?? [])])) {
      const day = workdays(plan.from, d);
      if (day > 0) flags.set(day, [...(flags.get(day) ?? []), d === p.date ? p.customer : `${p.customer}, later part`]);
    }
  const marks = [...flags].sort((a, b) => a[0] - b[0]);
  // Labels of dates that lie close together go on lines of their own.
  const ends: number[] = [];
  const placed = marks.map(([day, who]) => {
    const left = Math.min(day / H, 0.78), text = `${show(addWorkdays(plan.from, day))} ${who.join(" + ")}`;
    let line = ends.findIndex((e) => e < left);
    if (line < 0) line = ends.length;
    ends[line] = left + text.length * 0.0125;
    return { day, line, text, left };
  });

  return (
    <>
      <p className="soft swipe">Swipe the chart sideways to see the later weeks.</p>
      <div className="scroll" tabIndex={0} role="region" aria-label="Work week by week">
        <div className="gantt">
          <div className="lane flags" style={{ height: ends.length * 20 + 4 }}>
            <span />
            <div>{placed.map((m) => <span key={m.day} className="flag" style={{ left: `${m.left * 100}%`, top: m.line * 20 }}>{m.text}</span>)}</div>
          </div>
          <div className="body">
            <div className="grid" aria-hidden="true">
              {weeks.map((w) => <i key={w} style={{ left: at(w) }} />)}
              {marks.map(([d]) => <b key={d} style={{ left: at(d) }} />)}
            </div>
            {bars.map((b) => {
              const text = `${b.kind === "payback" ? "replace it" : b.way.label}, ${plural(b.days, "day")}`, width = text.length * 0.0115;
              const before = b.finish / H + width > 1 && b.start / H > width;
              return <div className="lane" key={b.piece.id + b.kind}>
                <span title={b.way.label}>{b.piece.name}</span>
                <div>
                  <span className={`bar ${b.kind}`} style={{ left: at(b.start), width: at(b.finish - b.start) }} />
                  <span className="after" style={before ? { right: `calc(${100 - (b.start / H) * 100}% + 6px)` } : { left: `calc(${at(b.finish)} + 6px)` }}>
                    {text}
                  </span>
                </div>
              </div>;
            })}
            {!bars.length && <div className="lane"><span>No work</span><div /></div>}
          </div>
          <div className="lane weeks"><span>Week of</span><div>{weeks.map((w, i) => (i % Math.ceil(weeks.length / 9) === 0
            ? <span key={w} style={{ left: at(w) }}>{show(addWorkdays(plan.from, w + 1)).slice(4)}</span> : null))}</div></div>
        </div>
      </div>
      <ul className="legend">{(Object.keys(KINDS) as (keyof typeof KINDS)[]).map((k) => <li key={k}><i className={`bar ${k}`} />{KINDS[k]}</li>)}</ul>
    </>
  );
}
