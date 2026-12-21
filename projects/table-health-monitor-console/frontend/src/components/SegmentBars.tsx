import type { Blame } from "../types";

export function SegmentBars({ rows }: { rows: Blame[] }) {
  return (
    <ul className="segbars">
      {rows.map((r) => (
        <li key={r.segment}>
          <span className="seg-name">{r.segment}</span>
          <span className="seg-track">
            <span className="seg-fill" style={{ width: `${Math.round(r.share * 100)}%` }} />
          </span>
          <span className="seg-pct">{Math.round(r.share * 100)}%</span>
        </li>
      ))}
    </ul>
  );
}
