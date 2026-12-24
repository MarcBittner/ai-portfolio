import { useEffect, useState } from "react";
import type { Choices, Module, Report } from "./api";
import { VERDICT, headline, num, weekEnd } from "./words";

export function Roadmap({ report, module, choices, onFixed, onEngineers }: {
  report: Report; module: Module; choices: Choices; onFixed: (name: string, fixed: boolean) => void; onEngineers: (n: number) => void;
}) {
  const [typed, setTyped] = useState(String(report.engineers));
  useEffect(() => setTyped(String(choices.engineers ?? report.engineers)), [choices.engineers, report.engineers]);
  const size = typed.trim() === "" ? NaN : Number(typed);
  const valid = size >= 0 && size <= 50;
  const v = VERDICT[module.verdict];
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
          <input type="number" min={0} max={50} step={1} value={typed} aria-invalid={!valid}
            onChange={(e) => { setTyped(e.target.value); const n = e.target.valueAsNumber; if (n >= 0 && n <= 50) onEngineers(n); }} /></label>
        <span className="hint">{num(report.engineers * report.focus)} engineer-weeks a week after support and reviews, less days away.
          {" "}{num(report.rates.people)} engineers work on the cut.</span>
      </div>
      {!valid && <p className="alert" role="alert">Type a number from 0 to 50. The answer below is for {num(report.engineers)}.</p>}
      <p className="verdict" role="status"><strong>{headline(report)}</strong> <span className={`pill ${v.tone}`}>{module.name}: {v.text}</span> {module.reason}</p>
      <div className="scroll">
        <table className="roadmap stack">
          <thead><tr><th scope="col">In priority order</th><th scope="col">Work, engineer-weeks</th><th scope="col">Date is fixed</th>
            <th scope="col">Promised</th><th scope="col">Ends now</th><th scope="col">Ends with the cut</th>
            {columns.map((w) => <th scope="col" key={w} className="week">{w}</th>)}</tr></thead>
          <tbody>
            {report.roadmap.map((r) => {
              const after = module.fit.finishes[r.name];
              const late = after === null || after > r.due;
              return (
                <tr key={r.name}><th scope="row">{r.name}</th><td data-label="Work, engineer-weeks">{num(r.weeks)}</td>
                  <td data-label="Date"><label className="check"><input type="checkbox" checked={choices.fixed[r.name] ?? r.fixed} aria-label={`${r.name}: date is fixed`}
                    onChange={(e) => onFixed(r.name, e.target.checked)} /> {choices.fixed[r.name] ?? r.fixed ? "fixed" : "can move"}</label></td>
                  <td data-label="Promised">week {r.due}</td><td data-label="Ends now">{r.finish ? `week ${r.finish}` : "never"}</td>
                  <td data-label="Ends with the cut" className={late ? "late" : ""}>{after ? `week ${after}` : "never"}{late && " ✕ late"}</td>
                  {columns.map((w) => cell(w, r.finish, after, r.due))}</tr>
              );
            })}
            <tr className="cutrow"><th scope="row">Cut {module.name}</th><td data-label="Work, engineer-weeks">{num(module.weeks)}</td><td /><td /><td />
              <td data-label="Ends">{module.fit.finish ? `week ${module.fit.finish}` : "never"}</td>
              {columns.map((w) => cell(w, null, module.fit.finish, null))}</tr>
          </tbody>
        </table>
      </div>
      <p className="hint"><span className="wide">○ ends now, ● ends with the cut, thick line: promised week. </span>Week 1 ends {weekEnd(report.starts_on, 1)},
        week {report.horizon} ends {weekEnd(report.starts_on, report.horizon)}.</p>
    </section>
  );
}
