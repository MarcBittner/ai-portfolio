import type { Knot } from "./knots";
import type { Order, Team } from "./plan";
import { listed, plural, week } from "./work";

export default function Steps({ best, team, groups, open }: { best: Order; team: Team; groups: Knot[]; open: (i: number) => void }) {
  if (!best.steps.length && !best.left.length) return <p>There is nothing to plan yet.</p>;
  const end = Math.max(team.contractEnd + 2, ...best.steps.map((s) => s.done)) * 1.02;
  const at = (n: number) => `${(100 * n) / end}%`;
  const inTime = best.steps.filter((s) => s.done <= team.contractEnd);
  return (
    <>
      <p>{inTime.length ? `${plural(inTime.length, "step")} ${inTime.length === 1 ? "is" : "are"} finished before the contractors leave: ${listed(inTime.map((s) => s.knot.tables.join(" + ")))}.` : "No step can be finished before the contractors leave."}
        {best.steps.some((s) => s.alone) && " Grey steps are built by in-house engineers alone, because the contractors could not hand them over in time."}</p>
      <ol className="steps">
        {best.steps.map((s, i) => (
          <li key={s.knot.id}>
            <div className="what"><b>{i + 1}. {s.knot.tables.join(" + ")}</b>
              <small>{plural(Math.round(s.hours), "hour")} ({Math.round(s.own)} in-house), {plural(s.moves.length, "endpoint")}, {plural(Math.round(s.tickets), "ticket")}{s.guarded ? ", guarded" : ""}</small></div>
            <div className="lane" aria-hidden="true"><span className="end" style={{ left: at(team.contractEnd) }} />
              <span className={`run ${s.alone ? "alone" : `g${groups.indexOf(s.knot) % 8}`}`} style={{ left: at(s.start), width: at(s.built - s.start) }} />
              <span className="watch" style={{ left: at(s.built), width: at(s.done - s.built) }} /></div>
            <span className="when">weeks {week(s.start)}–{week(s.done)}</span>
            <button onClick={() => open(i)}>Work order</button>
          </li>
        ))}
      </ol>
      <p className="small">Bar: building. Hatched: {plural(team.watch, "week")} of watching. Red line: the contract ends after week {team.contractEnd}. {groups.length > 7 ? "With more than 7 groups, each next step is the one with the most tickets for a week of work." : "Of all orders, this one keeps the most tickets out of the old app for the longest time."}</p>
      {best.left.map((l) => <p key={l.knot.id} className="warn"><b>Do not start {l.knot.tables.join(" + ")}.</b> {Number.isFinite(l.would) ? `It would run until week ${week(l.would)}${l.would > team.contractEnd ? `, ${plural(Math.ceil(l.would - team.contractEnd), "week")} after the contractors leave` : ""}.` : "Nobody has hours for it."}</p>)}
    </>
  );
}
