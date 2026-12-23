import { scaleLinear } from "d3-scale";
import type { FullRun } from "./types";
import { pct } from "./view";

export default function Composition({ rows }: { rows: FullRun["composition"] }) {
  const x = scaleLinear().domain([0, 0.7]).range([0, 190]);
  const groups = [...new Set(rows.map((r) => r.label))];
  return (
    <div className="groups">
      {groups.map((label) => {
        const mine = rows.filter((r) => r.label === label);
        return (
          <figure key={label}>
            <figcaption>{label}</figcaption>
            <svg viewBox={`0 0 320 ${mine.length * 44}`} role="img" aria-label={`${label}: population, sample and weighted shares`}>
              {mine.map((r, i) => (
                <g key={r.level} transform={`translate(0 ${i * 44})`}>
                  <text x="0" y="22">{r.level}</text>
                  <rect x="78" y="4" height="11" width={x(r.sample)} className="sample" />
                  <rect x="78" y="17" height="11" width={x(r.weighted)} className="weighted" />
                  <line x1={78 + x(r.population)} x2={78 + x(r.population)} y1="1" y2="32" className="target" />
                  <text x="272" y="22">{pct(r.weighted)}</text>
                </g>
              ))}
            </svg>
          </figure>
        );
      })}
    </div>
  );
}
