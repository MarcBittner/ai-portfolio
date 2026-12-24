import type { Choices, DateAnswer, Plan, Work } from "./api";
import { day, hours, SET_BY, STATUS } from "./words";

function without<T>(o: Record<string, T>, key: string): Record<string, T> {
  return Object.fromEntries(Object.entries(o).filter(([k]) => k !== key));
}

function Row({ w, choices, busy, broke, onChoose }: {
  w: Work; choices: Choices; busy: boolean; broke: boolean; onChoose: (next: Choices) => void;
}) {
  const name = `${w.college}, ${w.work}`;
  const setDate = (v: string) => onChoose({ ...choices,
    dates: v ? { ...choices.dates, [w.id]: v as DateAnswer } : without(choices.dates, w.id) });
  const setPerson = (v: string) => onChoose({ ...choices,
    people: v ? { ...choices.people, [w.id]: v } : without(choices.people, w.id) });
  const handed = w.person && w.person !== w.owner;
  return (
    <tr className={w.status.replace(" ", "-")}>
      <td><b>{w.id}</b></td>
      <td className="what">{w.work}<small>{w.needs}, {hours(w.hours)}</small></td>
      <td>{day(w.due)}<small>{SET_BY[w.set_by]}, {w.risk} risk</small></td>
      <td>
        <span className={`pill ${w.status.replace(" ", "-")}`}>{STATUS[w.status]}</span>
        <small>
          {(w.status === "moved" || w.status === "agreed") && `to ${day(w.by!)}`}
          {w.status === "late" && `done ${day(w.finish!)}`}
          {w.status === "on time" && broke && "breaks if nobody decides"}
        </small>
      </td>
      <td>
        <select aria-label={`Who does ${name}`} disabled={busy} value={choices.people[w.id] ?? ""} onChange={(e) => setPerson(e.target.value)}>
          <option value="">{w.person || "Nobody"}</option>
          {w.able.map((p) => <option key={p} value={p}>{p}: fixed</option>)}
        </select>
        <small>
          {handed && (w.owner ? `takes over from ${w.owner}` : "had no owner")}
          {w.handover > 0 && `, ${hours(w.handover)} handover`}{w.needs_access && ", needs an account"}
        </small>
      </td>
      <td>
        <select aria-label={`Date of ${name}`} disabled={busy} value={choices.dates[w.id] ?? ""} onChange={(e) => setDate(e.target.value)}>
          <option value="">By the rules</option>
          <option value="keep">Must not move</option>
          {w.movable && w.set_by === "contract" && !w.in_notice && <option value="ask">Ask as a favour</option>}
          {w.movable && <option value="agreed">New date agreed</option>}
          <option value="stop">Stop this work</option>
        </select>
        <small>{w.can_move}</small>
      </td>
    </tr>
  );
}

export function Promises({ plan, choices, busy, onChoose }: {
  plan: Plan; choices: Choices; busy: boolean; onChoose: (next: Choices) => void;
}) {
  const broke = new Set(plan.alone_missed);
  return (
    <section aria-labelledby="promises">
      <h2 id="promises">Every promise, and who keeps it</h2>
      <p className="lead">
        Change a name or a date and the plan is worked out again. Incidents come first, then legal dates, then contracts.
        A date moves only if the college can still be told in time, and the lowest risk times days of waiting goes first.
      </p>
      <div className="scroll">
        <table className="promises">
          <thead><tr><th>No.</th><th>Work</th><th>Due</th><th>In this plan</th><th>Who</th><th>Can the date move?</th></tr></thead>
          {plan.colleges.filter((c) => plan.work.some((w) => w.college === c)).map((c) => (
            <tbody key={c}>
              <tr className="college"><th colSpan={6} scope="rowgroup">{c}</th></tr>
              {plan.work.filter((w) => w.college === c).map((w) => (
                <Row key={w.id} w={w} choices={choices} busy={busy} broke={broke.has(w.id)} onChoose={onChoose} />
              ))}
            </tbody>
          ))}
        </table>
      </div>
    </section>
  );
}
