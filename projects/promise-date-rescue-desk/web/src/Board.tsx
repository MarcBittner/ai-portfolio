import type { Plan, Review } from "./types";
import { day } from "./view";

/** One row per work item, one column per working day, for a single run with the middle overrun and lateness. */
export default function Board({ review, plan }: { review: Review; plan: Plan }) {
  const { days, rows } = review.board;
  const slot = new Map(plan.promises.map((p, i) => [p.id, i % 8]));
  const support = (iso: string, name: string) => plan.support.some((s) => s.person === name && s.monday <= iso && iso < plus(s.monday, 7));
  const away = (iso: string, name: string) => plan.people.find((p) => p.name === name)!.away.some((a) => a.start <= iso && iso <= a.end);
  const weeks: { iso: string; span: number }[] = [];
  days.forEach((d, i) => (i === 0 || new Date(d + "T00:00:00Z").getUTCDay() === 1 ? weeks.push({ iso: d, span: 1 }) : weeks[weeks.length - 1].span++));
  const owners = plan.people.map((p) => p.name);
  return (
    <>
      <p className="key">
        {plan.promises.map((p) => <span key={p.id}><i className={`k p${slot.get(p.id)}`} /> {p.name} </span>)}
        <span><i className="k p0 rev" /> review by a second person</span>
        <span><i className="k sup" /> support week</span> <span><i className="k off" /> away</span>
        <span>◆ handover arrives</span> <span><i className="k mark" /> promised date</span>
      </p>
      <div className="scroll"><table className="board">
        <thead><tr><th>Person and work</th>{weeks.map((w) => <th key={w.iso} colSpan={w.span}>{day(w.iso).slice(4)}</th>)}</tr></thead>
        {owners.map((name) => (
          <tbody key={name}>
            <tr className="who"><th>{name}</th>{days.map((d) => <td key={d} className={away(d, name) ? "off" : support(d, name) ? "sup" : ""} title={`${name}, ${day(d)}${away(d, name) ? ": away" : support(d, name) ? ": on support duty" : ""}`} />)}</tr>
            {rows.filter((r) => r.owner === name).map((r) => (
              <tr key={r.id}><th>{r.title}</th>{days.map((d, i) => {
                const build = r.build.includes(i), rev = r.review.includes(i);
                const cls = `${build || rev ? `p${slot.get(r.promise)}` : ""} ${rev ? "rev" : ""} ${r.due === i ? "due" : ""}`;
                const what = build ? `${name} works on it` : rev ? `${r.reviewer} reviews it` : r.arrival === i ? "the handover arrives" : "";
                return <td key={d} className={cls} title={`${r.title}, ${day(d)}${what && ": " + what}`}>{r.arrival === i ? "◆" : ""}</td>;
              })}</tr>
            ))}
          </tbody>
        ))}
      </table></div>
      <p className="hint">One run with the middle overrun and the middle lateness. The chances above come from all runs, not from this picture.</p>
    </>
  );
}

const plus = (iso: string, n: number) => new Date(Date.parse(iso + "T00:00:00Z") + n * 864e5).toISOString().slice(0, 10);
