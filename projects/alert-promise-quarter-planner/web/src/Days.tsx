import { cause, run } from "./delivery";
import { type Judged, type Quarter, kept, platformWith } from "./plan";
import { clock, sayCause, whole } from "./view";

interface Props { q: Quarter; chosen: string[]; plan: string[]; now: Judged; goal: Judged; same: boolean; day: string; setDay: (d: string) => void }

export function Days({ q, chosen, plan, now, goal, same, day, setDay }: Props) {
  const p = platformWith(q, chosen);
  const shown = q.days.find((d) => d.id === day) ?? q.days[0];
  return (
    <section>
      <h2>How long an alert takes, day by day</h2>
      <p>Calculated second by second from the speed of each step, not measured in a live alert. Texts, app pushes and phone calls count. Email does not, because people may read it too late.</p>
      <div className="scroll"><table className="wide">
        <thead><tr><th>Day</th><th>People</th><th>Your plan</th><th>Why</th>{!same && <th>Best plan</th>}<th>Chart</th></tr></thead>
        <tbody>{q.days.map((d, i) => {
          const ok = kept(q, now.times[i]);
          return (
            <tr key={d.id}>
              <th>{d.name}</th><td data-l="People">{whole(d.people)}</td>
              <td data-l="Your plan" className={ok ? "ok" : "no"}>{ok ? "✓" : "✕"} {clock(now.times[i])}</td>
              <td className="why">{ok ? "Within the promise." : sayCause(cause(p, d, q.share / 100, q.minutes * 60), q.minutes * 60)}</td>
              {!same && <td data-l="Best plan" className={kept(q, goal.times[i]) ? "ok" : "no"}>{kept(q, goal.times[i]) ? "✓" : "✕"} {clock(goal.times[i])}</td>}
              <td><button className="plain" aria-pressed={shown.id === d.id} aria-label={`Show ${d.name}`} onClick={() => setDay(d.id)}>Show</button></td>
            </tr>
          );
        })}</tbody>
      </table></div>
      <Chart title={shown.name} minutes={q.minutes} share={q.share} yours={run(p, shown)} best={same ? null : run(platformWith(q, plan), shown)} />
    </section>
  );
}

const W = 760, H = 260, L = 72, R = 44, T = 24, B = 36;

function Chart({ title, minutes, share, yours, best }: { title: string; minutes: number; share: number; yours: number[]; best: number[] | null }) {
  const reach = (c: number[] | null) => { const i = c?.findIndex((v) => v >= share / 100) ?? 0; return i < 0 ? 0 : i; };
  const end = Math.min(3600, Math.max(minutes * 120, Math.ceil((Math.max(reach(yours), reach(best)) * 1.15) / 60) * 60));
  const x = (s: number) => L + ((W - L - R) * s) / end;
  const y = (v: number) => T + (H - T - B) * (1 - v);
  const path = (c: number[]) => {
    const step = Math.max(1, Math.floor(end / 240));
    let d = "";
    for (let s = 0; s <= end; s += step) d += `${s ? "L" : "M"}${x(s).toFixed(1)} ${y(c[s]).toFixed(1)}`;
    return d;
  };
  const gap = [1, 2, 5, 10, 15].find((m) => end / 60 / m <= 7)!;
  const marks = Array.from({ length: Math.floor(end / 60 / gap) + 1 }, (_, i) => i * gap);
  return (
    <figure>
      <figcaption>{title}: share of people reached, minute by minute</figcaption>
      <p className="legend"><i className="yours" /> Your plan {best && <><i className="best" /> Best plan</>} <i className="goal" /> Promise: {share}% within {minutes} min</p>
      <div className="scroll"><svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${title}. Your plan reaches ${share}% after ${clock(reach(yours) || null)}.`}>
        <rect x={x(0)} y={y(1)} width={x(minutes * 60) - x(0)} height={y(share / 100) - y(1)} className="zone" />
        {[0, 0.5, 1].map((v) => <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="gridline" /><text x={L - 6} y={y(v) + 4} textAnchor="end">{100 * v}%</text></g>)}
        <path d={`M${x(minutes * 60)} ${y(0)}V${y(share / 100)}H${x(0)}`} className="goalline" />
        <path d={path(yours)} className="yoursline" />
        {best && <path d={path(best)} className="bestline" />}
        {marks.map((m) => <g key={m}><text x={x(m * 60)} y={H - 8} textAnchor="middle">{m} min</text>
          <rect x={x(m * 60) - 14} y={T} width={28} height={H - T - B} fill="transparent"><title>{`${m} min: your plan ${Math.round(100 * yours[m * 60])}%${best ? `, best plan ${Math.round(100 * best[m * 60])}%` : ""}`}</title></rect></g>)}
      </svg></div>
    </figure>
  );
}
