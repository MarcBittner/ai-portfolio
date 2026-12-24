import type { Module, Report } from "./api";
import { num, weekEnd } from "./words";

export function Roadmap({ report, module, onFixed, onEngineers }: {
  report: Report; module: Module; onFixed: (name: string, fixed: boolean) => void; onEngineers: (n: number) => void;
}) {
  const ends = report.roadmap.flatMap((r) => [r.due, r.finish ?? 0, module.fit.finishes[r.name] ?? 0]);
  const weeks = Math.min(Math.max(report.horizon, module.fit.finish ?? 0, ...ends), 26);
  const columns = Array.from({ length: weeks }, (_, i) => i + 1);
  const cell = (w: number, now: number | null, cut: number | null, due: number | null) => {
    const marks = [now === w && "now", cut === w && "cut", due === w && "due"].filter(Boolean).join(" ");
    return <td key={w} className={`week ${marks}`}>{cut === w ? "●" : now === w ? "○" : ""}</td>;
  };
  return (
    <section aria-labelledby="roadmap-title">
      <h3 id="roadmap-title">What the roadmap pays for it</h3>
      <div className="row">
        <label>Engineers on the team{" "}
          <input type="number" min={0} max={50} step={1} value={report.engineers}
            onChange={(e) => { const n = e.target.valueAsNumber; if (n >= 0 && n <= 50) onEngineers(n); }} /></label>
        <span className="hint">{num(report.engineers * report.focus)} engineer-weeks a week after support and reviews, less days away.
          {" "}{num(report.rates.people)} engineers work on the cut.</span>
      </div>
      <div className="scroll">
        <table className="roadmap">
          <thead><tr><th scope="col">In priority order</th><th scope="col">Work</th><th scope="col">Date is fixed</th>
            <th scope="col">Promised</th><th scope="col">Now</th><th scope="col">With the cut</th>
            {columns.map((w) => <th scope="col" key={w} className="week">{w}</th>)}</tr></thead>
          <tbody>
            {report.roadmap.map((r) => {
              const after = module.fit.finishes[r.name];
              const late = after === null || after > r.due;
              return (
                <tr key={r.name}><th scope="row">{r.name}</th><td>{num(r.weeks)}</td>
                  <td><label className="check"><input type="checkbox" checked={r.fixed} aria-label={`${r.name}: date is fixed`}
                    onChange={(e) => onFixed(r.name, e.target.checked)} /> {r.fixed ? "fixed" : "can move"}</label></td>
                  <td>week {r.due}</td><td>{r.finish ? `week ${r.finish}` : "never"}</td>
                  <td className={late ? "late" : ""}>{after ? `week ${after}` : "never"}{late && " ✕ late"}</td>
                  {columns.map((w) => cell(w, r.finish, after, r.due))}</tr>
              );
            })}
            <tr className="cutrow"><th scope="row">Cut {module.name}</th><td>{num(module.weeks)}</td><td /><td /><td />
              <td>{module.fit.finish ? `week ${module.fit.finish}` : "never"}</td>
              {columns.map((w) => cell(w, null, module.fit.finish, null))}</tr>
          </tbody>
        </table>
      </div>
      <p className="hint">○ ends now, ● ends with the cut, right edge: promised week. Week 1 ends {weekEnd(report.starts_on, 1)},
        week {report.horizon} ends {weekEnd(report.starts_on, report.horizon)}.</p>
    </section>
  );
}
