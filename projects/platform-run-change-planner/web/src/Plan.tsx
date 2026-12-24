import { useState } from "react";
import { WEEKS, type Grid, type Item, type Option } from "./engine";
import { count, kept, list, num, wayOut } from "./words";

const average = (a: number[]) => a.reduce((x, y) => x + y, 0) / a.length;
const weeks = Array.from({ length: WEEKS }, (_, i) => i);

export function Plan({ option: o, items, musts, actual, reserve, next }: {
  option: Option; items: Item[]; musts: Set<string>; actual: Grid; reserve: Record<string, number>; next: () => void;
}) {
  const [replay, setReplay] = useState(false);
  const placed = replay ? o.replay : o.plan;
  const free = replay ? o.replayFree : o.free;
  const k = kept(o);
  const most = Math.max(1, ...Object.values(o.cap).flat());
  const order = o.order.filter((c) => o.plan[c].land !== null || musts.has(c));
  const late = Object.entries(o.backlog).map(([s, r]) => ({ s, h: Math.max(...r) })).filter((x) => x.h > 0.05);
  return <>
    <h2>{wayOut(o)}</h2>
    <p>{replay
      ? `Last quarter's run work comes again, week by week. ${k.broken.length ? `${list(k.broken)} would miss the new date.` : `All ${k.dates} new dates hold.`}${late.length ? ` Run work that does not fit waits for the next week, at most ${list(late.map((x) => `${num(x.h)} hours in ${x.s}`))}.` : ""}`
      : "Run hours are set aside first. Enhancements get only what is left, in the order below."}</p>
    <p className="next" role="group" aria-label="Which weeks to show">
      <button aria-pressed={!replay} onClick={() => setReplay(false)}>The plan</button>
      <button aria-pressed={replay} onClick={() => setReplay(true)}>Replay of last quarter</button>
    </p>
    <h3>Hours for each skill and week</h3>
    <p className="tiny phone">Swipe a table sideways to see all 13 weeks.</p>
    <p className="legend"><i className="run" /> Run <i className="change" /> Change <i className="idle" /> Not used <i className="short" /> Run work without a person</p>
    <div className="scroll"><table className="weeks">
      <thead><tr><th>Skill</th>{weeks.map((w) => <th key={w}>{w + 1}</th>)}</tr></thead>
      <tbody>{Object.keys(o.cap).map((skill) => <tr key={skill}>
        <th scope="row">{skill}<small>{replay ? `${num(average(actual[skill].slice(-WEEKS)))} run hours in an average week` : `${num(reserve[skill])} run hours a week`}</small></th>
        {weeks.map((w) => {
          const cap = o.cap[skill][w];
          const run = cap - free[skill][w];
          const change = Object.values(placed).reduce((a, p) => a + (p.used[skill]?.[w] ?? 0), 0);
          const short = replay ? o.backlog[skill][w] : Math.max(0, reserve[skill] - cap);
          const idle = Math.max(0, cap - run - change);
          const say = `${skill}, week ${w + 1}: ${num(cap)} hours. Run ${num(run)}, change ${num(change)}, not used ${num(idle)}${short > 0.05 ? `, run work without a person ${num(short)}` : ""}`;
          const h = (n: number) => ({ height: `${(56 * n) / most}px` });
          return <td key={w} title={say}><div className="col" role="img" aria-label={say}>{short > 0.05 && <i className="short" style={h(short)} />}{idle > 0.05 && <i className="idle" style={h(idle)} />}{change > 0.05 && <i className="change" style={h(change)} />}{run > 0.05 && <i className="run" style={h(run)} />}</div><small>{num(Math.round(run))}<br />{num(Math.round(change))}</small></td>;
        })}
      </tr>)}</tbody>
    </table></div>
    <p className="tiny">Under each column: run hours, then change hours, rounded.</p>
    <h3>Items in the order they get their hours</h3>
    <div className="scroll"><table className="weeks">
      <thead><tr><th>Item</th>{weeks.map((w) => <th key={w}>{w + 1}</th>)}</tr></thead>
      <tbody>{order.map((c) => {
        const item = items.find((i) => i.code === c)!;
        const p = placed[c];
        return <tr key={c}><th scope="row">{c} {item.name}{musts.has(c) && <span className="must">must land</span>}</th>
          {weeks.map((w) => {
            const hours = Object.values(p.used).reduce((a, r) => a + r[w], 0);
            const live = p.land === w + 1;
            return <td key={w} className={hours > 0.05 ? "work" : ""} title={hours > 0.05 ? `${c}, week ${w + 1}: ${num(hours)} hours` : undefined}>{live ? <b className="live">live</b> : hours > 0.05 ? num(Math.round(hours)) : ""}</td>;
          })}</tr>;
      })}</tbody>
    </table></div>
    {items.length > order.length && <p>{count(items.length - order.length, "item")} not started: {list(items.filter((i) => !order.includes(i.code)).map((i) => i.code))}.</p>}
    <p className="next"><button className="main" onClick={next}>Go to the decision note</button></p>
  </>;
}
