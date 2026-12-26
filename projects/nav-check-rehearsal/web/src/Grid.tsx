import { useEffect, useRef } from "react";
import type { Outcome, Row } from "./types";
import { bps, explain, fixed, grid, LEGEND, problems, sameDay } from "./view";

type Picked = { fund: string; nav_date: string } | null;

export function Grid({ rows, picked, onPick }: { rows: Row[]; picked: Picked; onPick: (r: Row) => void }) {
  const { days, funds } = grid(rows);
  const shown = (Object.keys(LEGEND) as Outcome[]).filter((o) => o !== "first day" && rows.some((r) => r.outcome === o));
  const box = useRef<HTMLDivElement>(null);
  const first = picked ?? problems(rows)[0];
  const focus = first ? days.indexOf(first.nav_date) : -1;
  // A phone shows few days at a time, so the grid opens on a day that matters.
  useEffect(() => {
    const cell = box.current?.querySelectorAll<HTMLElement>("thead th")[focus + 1];
    if (box.current && cell && focus >= 0) box.current.scrollLeft = cell.offsetLeft - box.current.clientWidth + 2 * cell.offsetWidth;
  }, [focus]);
  return (
    <>
      <ul className="legend">
        {shown.map((o) => (
          <li key={o}>
            <span className={`cell ${o.replace(" ", "-")}`} aria-hidden="true">{LEGEND[o].mark}</span>
            {LEGEND[o].label} <b>{rows.filter((r) => r.outcome === o).length}</b>
          </li>
        ))}
      </ul>
      <div className="scroll" ref={box} tabIndex={0} role="region" aria-label="Fund by day results">
        <table className="grid">
          <thead>
            <tr>
              <th scope="col">Fund</th>
              {days.map((d, i) => (
                <th key={d} scope="col" title={d}>
                  {(i === 0 || d.slice(5, 7) !== days[i - 1].slice(5, 7)) && (
                    <span className="month">{new Date(`${d}T12:00`).toLocaleString("en", { month: "short" })}</span>
                  )}
                  {Number(d.slice(8))}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {funds.map((f) => (
              <tr key={f.name}>
                <th scope="row">{f.name}<small>{f.assetClass}</small></th>
                {days.map((d) => {
                  const r = f.cells.get(d);
                  return (
                    <td key={d}>
                      {r && (
                        <button
                          type="button"
                          className={`cell ${r.outcome.replace(" ", "-")}${sameDay(picked, r) ? " picked" : ""}`}
                          title={`${f.name}, ${d}: ${LEGEND[r.outcome].label}`}
                          aria-label={`${f.name}, ${d}: ${LEGEND[r.outcome].label}`}
                          onClick={() => onPick(r)}
                        >
                          {LEGEND[r.outcome].mark}
                        </button>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

export function Proof({ row, addsBack }: { row: Row; addsBack: boolean }) {
  const paid = row.distribution
    ? `${row.distribution.toFixed(4)} per share, ${addsBack ? "added back" : "not added back"}`
    : "none";
  return (
    <div className="proof">
      <div>
        <p className={`tag ${row.outcome.replace(" ", "-")}`}>{LEGEND[row.outcome].label}</p>
        <h3>{row.fund}, {row.nav_date}</h3>
        <p>{explain(row)}</p>
        {row.known_error !== null && <p><b>The client's error log says:</b> {row.known_error || "no cause given"}.</p>}
      </div>
      <div className="scroll">
        <table className="sums">
          <tbody>
            <tr><th scope="row">NAV per share, day before to this day</th><td>{fixed(row.prior_nav, 4)} to {fixed(row.nav_per_share, 4)}</td></tr>
            <tr><th scope="row">Distribution</th><td>{paid}</td></tr>
            <tr><th scope="row">Fund move</th><td>{bps(row.fund_move_bps)}</td></tr>
            <tr><th scope="row">Benchmark, day before to this day</th><td>{fixed(row.prior_level, 2)} to {fixed(row.benchmark_level, 2)}</td></tr>
            <tr><th scope="row">Benchmark move</th><td>{bps(row.benchmark_move_bps)}</td></tr>
            <tr className="total"><th scope="row">Difference</th><td>{bps(row.difference_bps)}</td></tr>
            <tr><th scope="row">Tolerance for {row.asset_class}</th><td>{row.tolerance_bps} bps</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  );
}
