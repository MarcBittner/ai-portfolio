import { useState } from "react";
import type { Report } from "./types";
import { breakText, move } from "./view";

export function Plan({ report, plan, busy, onPlan }: { report: Report; plan: string[]; busy: boolean; onPlan: (p: string[]) => void }) {
  const [pick, setPick] = useState("");
  const chosen = report.menu.find((m) => m.id === pick) ?? report.menu[0];
  return (
    <section id="plan">
      <h2>The plan, in order</h2>
      <p>Each step counts as 2 minutes of work, a wait as its own length. Move a step and the table above changes.</p>
      {report.steps.length === 0 && <p><b>No steps yet.</b> Add one below, or press Propose a plan that locks out.</p>}
      <ol className="steps">
        {report.steps.map((s, i) => (
          <li key={i} className={s.undone && !s.closed_by ? "undone" : ""}>
            <div className="head">
              <span className="n">{i + 1}</span>
              <div><b>{s.label}</b><small>Done by {s.clock}. {s.about}</small></div>
              <div className="row tools">
                <button disabled={busy || i === 0} aria-label={`Move step ${i + 1} up`} onClick={() => onPlan(move(plan, i, -1))}>↑</button>
                <button disabled={busy || i === plan.length - 1} aria-label={`Move step ${i + 1} down`} onClick={() => onPlan(move(plan, i, 1))}>↓</button>
                <button disabled={busy} aria-label={`Remove step ${i + 1}`} onClick={() => onPlan(plan.filter((_, n) => n !== i))}>Remove</button>
              </div>
            </div>
            {s.undone && !s.closed_by && <p className="fault"><b>Did not hold:</b> {s.undone}</p>}
            {s.closed_by && <p className="cost"><b>Finished by step {s.closed_by}.</b> Until then: {s.undone}</p>}
            {s.breaks.length > 0 && <p className="cost">{s.breaks.map(breakText).join(". ")}.</p>}
            <details><summary>Commands</summary><pre>{s.commands.join("\n")}</pre></details>
          </li>))}
      </ol>
      {chosen && (
        <div className="add">
          <label>Add a step <select value={chosen.id} onChange={(e) => setPick(e.target.value)}>
            {report.menu.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}</select></label>
          <button disabled={busy || plan.length >= 80} onClick={() => onPlan([...plan, chosen.id])}>Add at the end</button>
          <small>{chosen.about} {chosen.breaks.map(breakText).join(". ")}</small>
        </div>)}
    </section>
  );
}
