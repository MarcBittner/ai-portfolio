import type { Answer } from "./types";
import { KIND, blocks, late, load } from "./view";

export function WeekGrid({ answer }: { answer: Answer }) {
  const { week, places, before, moved, room } = answer;
  const cols = blocks(week);
  const news = [
    ...moved.map((id) => {
      const now = places[id];
      return `${id} ${now ? `goes from ${before[id].person}, ${before[id].block} to ${now.person}, ${now.block}` : `(${before[id].person}, ${before[id].block}) has no slot this week`}`;
    }),
    ...Object.keys(places).filter((id) => !before[id]).map((id) => `${id} is new: ${places[id].person}, ${places[id].block}`),
  ];
  return (
    <section>
      <h2>The new plan for the week</h2>
      <p className="legend"><i className="chip directive">Directive</i><i className="chip audit">Assessors</i><i className="chip own">Own date</i><i className="chip none">No date</i>
        <i className="chip own is-late">Late</i><span>↻ moved since Friday</span><span className="swipe">Swipe the table for the rest of the week.</span></p>
      <div className="scroll" tabIndex={0} role="region" aria-label="Plan by person and day">
        <table className="grid">
          <thead><tr><th>Person</th>{cols.map((c) => {
            const w = week.windows.find((x) => c === `${x.day} window`);
            return <th key={c} className={w ? "win" : ""}>{c}{w && <small>{w.hours} h: {w.systems.join(", ")}</small>}</th>;
          })}<th>Desk hours used</th></tr></thead>
          <tbody>{week.people.map((p) => {
            const l = load(answer, p.name);
            return (
              <tr key={p.name}>
                <th>{p.name}<small>{p.can.join(", ")}</small></th>
                {cols.map((c) => {
                  const away = p.away.some((d) => c.startsWith(d));
                  const jobs = week.jobs.filter((j) => places[j.id]?.person === p.name && places[j.id].block === c);
                  return (
                    <td key={c} className={away ? "away" : c.endsWith("window") ? "win" : ""}>
                      {away && "out"}
                      {!away && !c.endsWith("window") && <small>{room[p.name][c] ? `room for ${room[p.name][c]} h` : "no desk time"}</small>}
                      {jobs.map((j) => <i key={j.id} title={j.name} className={`chip ${j.kind} ${late(j, places[j.id]) ? "is-late" : ""}`}>{moved.includes(j.id) && "↻ "}{j.id} {j.hours} h</i>)}
                    </td>
                  );
                })}
                <td>{l.used} of {Math.round(l.room * 10) / 10} h</td>
              </tr>
            );
          })}</tbody>
        </table>
      </div>
      {news.length > 0 && <><p className="tell"><b>Tell the team</b></p><ul>{news.map((n) => <li key={n}>{n}</li>)}</ul></>}
    </section>
  );
}

export function Jobs({ answer }: { answer: Answer }) {
  const { week, places } = answer;
  return (
    <details>
      <summary>All {week.jobs.length} jobs with dates and slots</summary>
      <div className="scroll" tabIndex={0} role="region" aria-label="All jobs">
        <table>
          <thead><tr><th>Id</th><th>Job</th><th>Hours</th><th>Skill</th><th>Due</th><th>Date set by</th><th>Slot</th></tr></thead>
          <tbody>{week.jobs.map((j) => (
            <tr key={j.id} className={late(j, places[j.id]) ? "is-late" : ""}>
              <td>{j.id}</td><td>{j.name}</td><td>{j.hours}</td><td>{j.skill}</td><td>{j.due}</td><td>{KIND[j.kind]}</td>
              <td>{places[j.id] ? `${places[j.id].block}, ${places[j.id].person}` : "none this week"}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </details>
  );
}
