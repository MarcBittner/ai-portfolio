import type { Plan, Row } from "./types";
import { daysLeft, groups, KIND, showDate, summary } from "./view";

interface Props {
  plan: Plan; today: string; active: Row | null; busy: boolean;
  onActive: (r: Row | null) => void; onDecide: (id: string, value: string) => void;
}

function Change({ row }: { row: Row }) {
  if (row.status === "waits") return <span className="tag waits">Open</span>;
  if (row.status === "off") return <b>Taken off</b>;
  if (row.status === "stays" || row.status === "done") return <span>{row.after ? "Same date" : "No date"}</span>;
  return <b>{showDate(row.after)}</b>;
}

export function PlanTable({ plan, today, active, busy, onActive, onDecide }: Props) {
  return (
    <>
      {plan.refused.length > 0 && <div className="refused">
        <h3>{plan.refused.length} claim{plan.refused.length === 1 ? "" : "s"} of this reading refused</h3>
        <ul>{plan.refused.map((r, i) => <li key={i}><b>{r.claim}.</b> {r.reason}{r.quote && <q>{r.quote}</q>}</li>)}</ul>
      </div>}

      {plan.holds.map((h) => <fieldset key={h.id} className={h.answer ? "hold answered" : "hold"} disabled={busy}>
        <legend>{h.answer ? "Your answer" : "A person must decide"}</legend>
        <p>{h.question}</p>
        {h.options.length > 4
          ? <select aria-label="Your answer" value={h.answer ?? ""} onChange={(e) => onDecide(h.id, e.target.value)}>
              <option value="" disabled>Choose what this date is</option>
              {h.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          : <div className="answers">{h.options.map((o) => <button key={o.value} aria-pressed={h.answer === o.value} onClick={() => onDecide(h.id, o.value)}>
              {o.label}{o.value === h.suggested && <small>{h.kind === "weekday" ? "the earlier, safer date" : "suggested"}</small>}</button>)}</div>}
      </fieldset>)}

      <p className="sum">{summary(plan, today)}</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Deadline</th><th>Calendar now</th><th>After the order</th></tr></thead>
          {groups(plan.rows).map((g) => <tbody key={g.title} className={g.tone}>
            <tr className="group"><th colSpan={3} scope="rowgroup">{g.title} <span>{g.rows.length}</span></th></tr>
            {g.rows.map((r) => {
              const on = active?.id === r.id;
              return [
                <tr key={r.id} className={on ? "on" : ""}>
                  <td><button className="name" aria-expanded={on} onClick={() => onActive(on ? null : r)}>{r.name}</button>
                    <small>{r.status === "new" ? "New in this order" : KIND[r.kind]}</small></td>
                  <td>{showDate(r.before)}</td>
                  <td><Change row={r} />{r.warnings.length > 0 && <span className="tag warn">Check</span>}</td>
                </tr>,
                (on || r.warnings.length > 0) && <tr key={`${r.id}-why`} className={`why ${on ? "on" : ""}`}><td colSpan={3}>
                  {r.warnings.map((w) => <p key={w} className="warn">{w}</p>)}
                  {on && <ol>{r.why.map((s, i) => <li key={i}>{s}</li>)}</ol>}
                  {on && r.after && r.status !== "done" && <p className="left">Due {daysLeft(r.after, today)}.</p>}
                </td></tr>,
              ];
            })}
          </tbody>)}
        </table>
      </div>
      <p className="hint">Press a deadline to see how its date was counted.</p>
    </>
  );
}
