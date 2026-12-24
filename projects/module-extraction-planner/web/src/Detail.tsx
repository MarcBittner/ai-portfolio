import { useState } from "react";
import type { Choices, Report } from "./api";
import { Drill } from "./Drill";
import { Handover } from "./Handover";
import { Roadmap } from "./Roadmap";
import { DESIGN, VERDICT, gain, num, sharedText, weeks, workText } from "./words";

export function Detail({ report, name, choices, change }: {
  report: Report; name: string; choices: Choices; change: (edit: (c: Choices) => Choices) => void;
}) {
  const [open, setOpen] = useState<string | null>(null);
  const m = report.modules.find((x) => x.name === name)!;
  const v = VERDICT[m.verdict];
  const shared = m.boundary.work.filter((w) => w.kind === "shared");
  const other = m.boundary.work.filter((w) => w.kind !== "shared");
  const unowned = m.boundary.gaps.filter((g) => g.kind === "table_without_owner").map((g) => g.name);

  return (
    <article className="detail" aria-labelledby="detail-title">
      <header>
        <h2 id="detail-title">{m.name} <span className={`pill ${v.tone}`}>{v.mark} {v.text}</span></h2>
        <p className="reason">{m.reason}</p>
        {m.verdict === "unsafe" && m.fit.fits && <p className="hint">The calendar would allow it: done in week {m.fit.finish}. The data does not.</p>}
        <p className="sum">
          {m.at_least && "At least "}<strong>{num(m.weeks)}</strong> engineer-weeks of work ({num(report.rates.move_module)} to move the module,{" "}
          {num(m.weeks - report.rates.move_module)} for what is below). Incidents across this boundary cost{" "}
          <strong>{num(m.lost_days)}</strong> engineer-days last quarter. Gain in the first year: <strong>{gain(m)}</strong> engineer-weeks.
        </p>
      </header>

      {m.gap_notes.length > 0 && (
        <section className="gaps" aria-label="Not proven yet">
          <h3>What the log cannot prove</h3>
          <ul>{m.gap_notes.map((g) => <li key={g}>{g}</li>)}</ul>
          {unowned.map((t) => (
            <label key={t}>Owner of <code>{t}</code>{" "}
              <select value="" onChange={(e) => change((c) => ({ ...c, owners: { ...c.owners, [t]: e.target.value } }))}>
                <option value="" disabled>Choose a module</option>
                {report.modules.map((x) => x.name).sort().map((x) => <option key={x}>{x}</option>)}
              </select></label>
          ))}
        </section>
      )}

      <section aria-labelledby="breaks-title">
        <h3 id="breaks-title">What the cut breaks</h3>
        {shared.length === 0 && <p>No transaction in this log writes on both sides.</p>}
        {shared.map((w) => (
          <div key={w.entry} className={`tx ${w.safe ? "" : "unsafe"}`}>
            <button type="button" className="txhead" aria-expanded={open === w.entry} onClick={() => setOpen(open === w.entry ? null : w.entry)}>
              <span className="arrow">{open === w.entry ? "▾" : "▸"}</span>
              <strong>{w.entry}</strong>
              <span>{sharedText(w)}</span>
              <span className="how">{w.safe ? "✓" : "✕"} {DESIGN[w.design]}, {weeks(w.weeks)}</span>
            </button>
            {open === w.entry && (
              <Drill work={w} runs={report.drills[w.shape!]} module={m.name}
                onDesign={(d) => change((c) => {
                  const designs = { ...c.designs, [w.entry]: d };
                  if (d === w.best_design) delete designs[w.entry];
                  return { ...c, designs };
                })} />
            )}
          </div>
        ))}
        {other.length > 0 && (
          <ul className="other">{other.map((w) => <li key={w.kind + w.entry + w.tables.join()}><span>{workText(w, m.name)}</span> <b>{weeks(w.weeks)}</b></li>)}</ul>
        )}
      </section>

      <Roadmap report={report} module={m}
        choices={choices}
        onFixed={(n, value) => change((c) => {
          const { [n]: before, ...fixed } = c.fixed;
          return { ...c, fixed: before === undefined ? { ...fixed, [n]: value } : fixed };
        })}
        onEngineers={(engineers) => change((c) => ({ ...c, engineers }))} />
      <Handover module={m} />
    </article>
  );
}
