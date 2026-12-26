import type { State } from "./App";
import { NEVER, type Outcome, SKILLS, mondayOf, toDay, weekDate } from "./engine";
import { count, day, finished } from "./words";

export function Timeline({ state, out, onOrder }: { state: State; out: Outcome; onOrder: (order: string[]) => void }) {
  const { plan, order } = state;
  const last = Math.max(4, ...out.firms.flatMap((f) => f.runs.flatMap((r) => Object.keys(r.weeks).map(Number))), ...out.firms.filter((f) => f.seasonWeek < NEVER).map((f) => f.seasonWeek));
  const weeks = Array.from({ length: last + 1 }, (_, w) => w);
  const start = toDay(mondayOf(plan.start));
  const busyWeek = (w: number) => Boolean(out.usedByWeek[w]);
  const cap = (w: number, k: number) => plan.hours[k] + (w < plan.extraWeeks ? plan.extra[k] : 0);
  const move = (i: number, by: number) => {
    const next = [...order];
    next.splice(i + by, 0, next.splice(i, 1)[0]);
    onOrder(next);
  };
  return (
    <section className="panel">
      <h2>Who gets the hours, week by week</h2>
      <p className="soft">The firm at the top gets the team's hours first. Shaded weeks are that firm's busy season.
        {" "}{SKILLS.map((s, k) => <span key={s} className={`key s${k}`}>{s}</span>)}</p>
      <div className="scroll" tabIndex={0} role="region" aria-label="Weekly plan, scrolls sideways">
        <table className="weeks">
          <thead>
            <tr><th scope="col">Order</th>{weeks.map((w) => <th key={w} scope="col" className={busyWeek(w) ? "" : "idle"}>{busyWeek(w) ? day(weekDate(plan.start, w)) : <span className="sr">{day(weekDate(plan.start, w))}, no work</span>}</th>)}</tr>
          </thead>
          <tbody>
            {out.firms.map((r, i) => {
              const firm = plan.firms.find((f) => f.id === r.id)!;
              return (
                <tr key={r.id} className={r.below ? "below" : ""}>
                  <th scope="row">
                    <div className="who">
                      <span className="move">
                        <button aria-label={`Move ${firm.name} up`} disabled={i === 0} onClick={() => move(i, -1)}>▲</button>
                        <button aria-label={`Move ${firm.name} down`} disabled={i === order.length - 1} onClick={() => move(i, 1)}>▼</button>
                      </span>
                      <span>
                        <b>{i + 1}. {firm.name}</b>
                        <small>{count(firm.files)} files, {count(firm.staff)} staff</small>
                        <small className={r.below ? "bad" : "ok"}>{r.below ? "Below the floor in season" : r.floorWeek < 0 ? (firm.closing ? "Floor due at closing" : "Floor in place") : `Floor ${finished(plan, r.floorWeek)}${r.slack === null ? "" : r.slack ? `, ${r.slack} wk spare` : ", none spare"}`}</small>
                      </span>
                    </div>
                  </th>
                  {weeks.map((w) => {
                    const monday = start + w * 7;
                    const frozen = Boolean(firm.freezeFrom) && monday + 4 >= toDay(firm.freezeFrom) && monday <= toDay(firm.freezeTo);
                    const early = toDay(firm.closes) > monday;
                    return (
                      <td key={w} className={`${frozen ? "frozen" : ""}${early ? " early" : ""}`}>
                        {r.runs.filter((x) => x.weeks[w]).map((x) => {
                          const step = plan.steps.find((s) => s.id === x.step)!;
                          const failed = x.failed === w;
                          const state = failed ? "fails, rolled back" : x.last === w ? "finished" : "goes on";
                          return <span key={x.step} className={`chip s${step.skill}${failed ? " failed" : x.last === w ? "" : " part"}`} title={`${step.name}: ${x.weeks[w]} hours, ${state}`}>{step.short}{failed ? " fails" : x.last === w ? "" : " ..."}<i>{x.weeks[w]}h</i></span>;
                        })}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            {SKILLS.map((s, k) => (
              <tr key={s}><th scope="row"><small>{s}, hours used</small></th>
                {weeks.map((w) => {
                  const used = out.usedByWeek[w]?.[k] ?? 0;
                  return <td key={w} className={used > 0 && used >= cap(w, k) ? "full" : ""}>{busyWeek(w) ? `${used}/${cap(w, k)}` : ""}</td>;
                })}
              </tr>
            ))}
          </tfoot>
        </table>
      </div>
      <p className="soft small">"..." means the step goes on in a later week. Hours in bold red are used up in that week. Scroll the table sideways for later weeks.</p>
    </section>
  );
}
