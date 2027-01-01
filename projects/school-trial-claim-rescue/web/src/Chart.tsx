import { useState } from "react";
import { allowedDifference, CAUTIOUS, OPTIMISTIC, type Attrition, type Boundary } from "./attrition";

interface Dot { label: string; at: Attrition; kind: "now" | "plan" }
const W = 400, H = 250, L = 30, R = 18, T = 12, B = 40;

/** Schools lost overall against the difference between the groups, with the line of the chosen boundary. */
export function AttritionChart({ now, plan, boundary, broken }: { now: Attrition; plan: Attrition | null; boundary: Boundary; broken: boolean }) {
  const [over, setOver] = useState<Dot | null>(null);
  const dots: Dot[] = [{ label: "Today", at: now, kind: "now" }, ...(plan ? [{ label: "With your repairs", at: plan, kind: "plan" as const }] : [])];
  const top = Math.max(20, ...dots.map((d) => Math.ceil(d.at.differential / 10) * 10 + (d.at.differential % 10 > 8 ? 5 : 0)));
  const right = Math.max(40, ...dots.map((d) => Math.ceil(d.at.overall / 10) * 10));
  const x = (v: number) => L + (v / right) * (W - L - R);
  const y = (v: number) => H - B - (v / top) * (H - T - B);
  const path = (b: Boundary) => {
    const end = Math.min(right, (b === "cautious" ? CAUTIOUS : OPTIMISTIC).length - 1);
    return Array.from({ length: end + 1 }, (_, o) => `${x(o).toFixed(1)},${y(allowedDifference(o, b)!).toFixed(1)}`).join(" L");
  };
  const last = Math.min(right, (boundary === "cautious" ? CAUTIOUS : OPTIMISTIC).length - 1);
  const other: Boundary = boundary === "cautious" ? "optimistic" : "cautious";
  const ticks = (max: number) => Array.from({ length: Math.floor(max / 10) + 1 }, (_, i) => i * 10);
  const same = plan && Math.hypot(x(plan.overall) - x(now.overall), y(plan.differential) - y(now.differential)) < 30;
  return (
    <figure className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={dots.map((d) => `${d.label}: ${d.at.overall.toFixed(1)}% of schools lost, groups ${d.at.differential.toFixed(1)} points apart.`).join(" ")}>
        <path className="low" d={`M${x(0)},${y(0)} L${path(boundary)} L${x(last)},${y(0)} Z`} />
        {ticks(top).map((v) => <g key={v}><line className="grid" x1={L} x2={W - R} y1={y(v)} y2={y(v)} /><text className="tick" x={L - 8} y={y(v) + 4} textAnchor="end">{v}</text></g>)}
        {ticks(right).map((v) => <text className="tick" key={v} x={x(v)} y={H - B + 18} textAnchor="middle">{v}%</text>)}
        <path className="line other" d={`M${path(other)}`} />
        <path className="line" d={`M${path(boundary)}`} />
        <text className="in" x={x(1)} y={y(1.2)}>Low loss: assignment still counts</text>
        <text className="in" x={W - R - 4} y={T + 14} textAnchor="end">High loss</text>
        <text className="tick" x={W - R} y={H - 6} textAnchor="end">All schools lost</text>
        {plan && !same && <line className="move" x1={x(now.overall)} y1={y(now.differential)} x2={x(plan.overall)} y2={y(plan.differential)} />}
        {dots.map((d) => {
          const flip = x(d.at.overall) > W * 0.62;
          return (
            <g key={d.kind} onPointerEnter={() => setOver(d)} onPointerLeave={() => setOver(null)}>
              <circle cx={x(d.at.overall)} cy={y(d.at.differential)} r="20" fill="transparent" />
              {d.kind === "plan" && broken
                ? <path className="dot plan crossed" d={`M${x(d.at.overall) - 7},${y(d.at.differential) - 7} l14,14 m0,-14 l-14,14`} />
                : <circle className={`dot ${d.kind}`} cx={x(d.at.overall)} cy={y(d.at.differential)} r="7" />}
              <text className="name" x={x(d.at.overall) + (flip ? -13 : 13)} y={y(d.at.differential) + (same && d.kind === "plan" ? 20 : -8)} textAnchor={flip ? "end" : "start"}>
                {d.label}{d.kind === "plan" && broken ? " (does not count)" : ""}
              </text>
            </g>
          );
        })}
      </svg>
      <figcaption>
        {over
          ? `${over.label}: ${over.at.lostTool} of ${over.at.tool} tool schools and ${over.at.lostComparison} of ${over.at.comparison} comparison schools lost. ${over.at.overall.toFixed(1)}% overall, ${over.at.differential.toFixed(1)} points apart, ${over.at.allowed === null ? "past the end of the table" : `${over.at.allowed.toFixed(1)} allowed`}.`
          : `Up: how many points apart the two groups are. Solid line: the ${boundary} boundary. Dashed: the ${other} one.`}
      </figcaption>
    </figure>
  );
}
