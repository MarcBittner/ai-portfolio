import { useEffect, useRef, useState } from "react";
import type { Plan, Stage, Start } from "./types";
import { TABLES, cell, shortDay, spans } from "./view";

export function Grid({ start, plan, stage }: { start: Start; plan: Plan | null; stage: Stage }) {
  const [at, setAt] = useState<{ model: string; day: string } | null>(null);
  const [sql, setSql] = useState("");
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    setAt(null);
    // On a phone the first marked day can be off to the right.
    const first = box.current?.querySelector<HTMLElement>("td.planned");
    if (first && box.current) box.current.scrollLeft = first.offsetLeft - 140;
  }, [plan]);
  useEffect(() => {
    setSql("");
    if (!at) return;
    let live = true;
    fetch(`/api/sql/${at.model}/${at.day}`).then((r) => r.json()).then((b: { sql?: string }) => { if (live) setSql(b.sql ?? ""); }).catch(() => undefined);
    return () => { live = false; };
  }, [at]);

  const chosen = at && cell(at.model, at.day, start, plan, stage);
  return (
    <>
      <div className="key small">
        <span><i className="k planned" /> to rebuild</span><span><i className="k built" /> {stage.at === "published" ? "rebuilt and published" : "rebuilt in the copy"}</span><span><i className="k habit" /> what the nightly job rebuilds</span>
        {"proof" in stage && <span><i className="k missed" /> stays wrong with the nightly job</span>}
      </div>
      <div className="scroll" ref={box}>
        <table className="grid">
          <thead>
            <tr><th scope="col">Table</th>{start.weeks.map((w, i) => <th key={w} scope="col" colSpan={spans("article_week", start)[i].span}>{shortDay(w)}</th>)}</tr>
          </thead>
          <tbody>
            {start.models.map((m) => (
              <tr key={m}>
                <th scope="row" title={TABLES[m]}>{m}</th>
                {spans(m, start).map(({ day, span }) => {
                  const c = cell(m, day, start, plan, stage);
                  const what = `${m}, ${shortDay(day)}${c.built ? ", rebuilt" : c.planned ? ", to rebuild" : ""}${c.missed ? ", stays wrong with the nightly job" : ""}`;
                  const cls = [c.habit && "habit", c.planned && "planned", c.built && "built", c.missed && "missed", at?.model === m && at.day === day && "at"].filter(Boolean).join(" ");
                  return <td key={day} colSpan={span} className={cls}>{c.planned ? <button aria-label={what} title={what} onClick={() => setAt({ model: m, day })} /> : <span title={what} />}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {at && chosen ? (
        <div className="why" aria-live="polite">
          <p><b>{at.model}, {at.model === "article_week" ? "week from " : ""}{shortDay(at.day)}.</b> {chosen.why}</p>
          <p className="small muted">{TABLES[at.model]}.</p>
          {sql && <details><summary>SQL of this step</summary><pre>{sql}</pre></details>}
        </div>
      ) : (
        <p className="small muted">{plan && plan.steps.length > 0 ? "Press a marked cell to see why it is in the plan, and the SQL that builds it." : "One cell is one day of one table. The last row has one cell a week."}</p>
      )}
    </>
  );
}
