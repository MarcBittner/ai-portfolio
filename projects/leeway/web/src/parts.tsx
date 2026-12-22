import { type ReactNode, useEffect, useState } from "react";
import { api } from "./api";
import { type Case, dec, label, pct, type Row, VERDICT, type Verdict } from "./model";

export function useData<T>(path: string | null): { data: T | null; error: string } {
  const [state, set] = useState<{ path: string | null; data: T | null; error: string }>({ path: null, data: null, error: "" });
  useEffect(() => {
    if (!path) return;
    let live = true;
    api<T>(path)
      .then((data) => live && set({ path, data, error: "" }))
      .catch((e: Error) => live && set({ path, data: null, error: e.message }));
    return () => {
      live = false;
    };
  }, [path]);
  return state.path === path ? state : { data: null, error: "" };
}

export const Badge = ({ v }: { v: Verdict }) => <span className={`badge ${v}`}>{VERDICT[v].word}</span>;

export const Wait = ({ error }: { error: string }) => <p className={error ? "error" : "muted"}>{error || "Loading."}</p>;

export const Stat = ({ label, value, note }: { label: string; value: ReactNode; note?: ReactNode }) => (
  <div className="stat">
    <div className="stat-label">{label}</div>
    <div className="stat-value">{value}</div>
    {note && <div className="stat-note">{note}</div>}
  </div>
);

export function Cases({ cases, empty }: { cases: Case[]; empty: string }) {
  if (!cases.length) return <p className="muted">{empty}</p>;
  return (
    <ul className="cases">
      {cases.map((c) => (
        <li key={c.id}>
          <div className="case-head">
            <code>{c.id}</code>
            {c.year && <span>{c.year}</span>}
            <span className={c.approved ? "yes" : "no"}>Expert {c.approved ? "approved" : "denied"}</span>
          </div>
          <p>{c.facts || "No facts recorded in this review."}</p>
        </li>
      ))}
    </ul>
  );
}

/** One row per case type: the floor of its rule, approving everything, and the target, on a shared axis. */
export function FloorChart({ rows, target, strict, onPick }: { rows: Row[]; target: number; strict: number; onPick: (t: string) => void }) {
  const [width, setWidth] = useState(720);
  const [box, setBox] = useState<HTMLDivElement | null>(null);
  useEffect(() => {
    if (!box) return;
    const o = new ResizeObserver(([e]) => setWidth(Math.max(280, e.contentRect.width)));
    o.observe(box);
    return () => o.disconnect();
  }, [box]);
  const narrow = width < 560;
  const left = narrow ? 8 : 290;
  const step = narrow ? 44 : 30;
  const top = 26;
  const inner = width - left - 16;
  const x = (v: number) => left + Math.max(0, Math.min(1, (v - 0.2) / 0.8)) * inner;
  const height = top + rows.length * step + 34;
  return (
    <div ref={setBox}>
      <svg width={width} height={height} role="img" aria-label="Floor of each rule against the target">
        {[0.2, 0.4, 0.6, 0.8, 1].map((t) => (
          <g key={t}>
            <line x1={x(t)} x2={x(t)} y1={top - 6} y2={height - 30} className="grid" />
            <text x={x(t)} y={height - 16} textAnchor={t === 1 ? "end" : t === 0.2 ? "start" : "middle"} className="axis">
              {Math.round(t * 100)} %
            </text>
          </g>
        ))}
        <line x1={x(target)} x2={x(target)} y1={top - 12} y2={height - 30} className="target" />
        <text x={x(target) - 4} y={12} textAnchor="end" className="axis strong">
          target {pct(target)}
        </text>
        <line x1={x(strict)} x2={x(strict)} y1={top - 12} y2={height - 30} className="strict" />
        <text x={x(strict) + 3} y={12} className="axis">
          {pct(strict)}
        </text>
        {rows.map((r, i) => {
          const y = top + i * step + (narrow ? 28 : 14);
          const floor = r.covered ? r.floor : null;
          return (
            <g key={r.type} className="pick" tabIndex={0} role="button" aria-label={`${label(r)}: ${VERDICT[r.verdict].word}`} onClick={() => onPick(r.type)} onKeyDown={(e) => e.key === "Enter" && onPick(r.type)}>
              <rect x={0} y={y - (narrow ? 26 : 14)} width={width} height={step - 2} className="hit" />
              <text x={narrow ? 8 : left - 10} y={narrow ? y - 12 : y + 4} textAnchor={narrow ? "start" : "end"} className="name">
                {label(r).length > 44 ? `${label(r).slice(0, 43)}…` : label(r)}
              </text>
              <line x1={x(0.2)} x2={x(1)} y1={y} y2={y} className="lane" />
              <rect x={x(r.approve_all.precision) - 1.5} y={y - 8} width={3} height={16} className="base">
                <title>Approving everything is right {pct(r.approve_all.precision, 1)}</title>
              </rect>
              {floor !== null && (
                <circle cx={x(floor)} cy={y} r={6} className={`dot ${r.verdict}`}>
                  <title>
                    Floor {dec(floor)} on {r.covered} covered later cases
                  </title>
                </circle>
              )}
              {floor === null && (
                <text x={x(0.2) + 4} y={narrow ? y + 4 : y - 4} className="axis note">
                  no rule approves anything
                </text>
              )}
            </g>
          );
        })}
      </svg>
      <p className="legend">
        <span><i className="key dot suggest" /> floor of the rule (colour = verdict)</span>
        {rows.some((r) => r.verdict === "no_ai") && <span><i className="key ring" /> no AI needed: the floor of approving every case</span>}
        <span><i className="key base" /> share right if everything is approved</span>
        <span>Axis starts at 20 %. Select a row to open it.</span>
      </p>
    </div>
  );
}
