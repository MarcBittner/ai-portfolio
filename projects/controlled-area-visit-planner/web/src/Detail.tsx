import { Tag } from "./App";
import { byDoors, cleared, inText, routeOf } from "./engine";
import type { World } from "./engine";
import { hours } from "./io";
import type { Row } from "./io";

export default function Detail({ w, r, take, remove }: { w: World; r: Row; take: (w: World, what: string) => void; remove: () => void }) {
  const v = w.visits.find((x) => x.id === r.id), i = w.items.find((x) => x.id === r.id), route = v && routeOf(w, v);
  const during = v ? w.items.filter((x) => x.from < v.to && v.from < x.to && x.category !== "EAR99") : [];
  const never = r.found.some((f) => f.never);
  return (
    <section className="open">
      <div className="bar"><h2>{r.name} <Tag r={r} /></h2><button onClick={remove}>Take out of the week</button></div>
      <p>{r.time}. {v && <>{route ? `From ${inText(w, v.entrance)} by ${byDoors(route.doors)} to ${inText(w, v.dest)}.` : ""} {v.escort ? `Escort: ${w.people.find((p) => p.id === v.escort)?.name}.` : "No escort."}</>}{i && <>{i.law} {i.category}, in {inText(w, i.room)}. {i.crew} {i.crew === 1 ? "person works" : "people work"} on it.</>}</p>
      {r.found.map((f, n) => <p key={n} className="finding"><b>{f.text}</b></p>)}
      {!r.found.length && <p className="finding good"><b>{v ? "They pass nothing they are not cleared for." : "Each way in from a lower zone is locked, shut or guarded for the whole stay."}</b></p>}
      {r.found.length > 0 && <>
        <h3>{r.ways.length ? "What would clear it, cheapest first" : "Nothing this planner can change would clear it"}</h3>
        {!r.ways.length && <p>Take it out of the week, or change the plan under "Change the plan" below.</p>}
        <ul className="ways">{r.ways.map((x) => <li key={x.text}><button onClick={() => take(x.world, `${x.text}.`)}>Take this step</button><span><b>{x.text}</b> <span className="small">{x.hours ? `Costs ${hours(x.hours)} of work.` : "Costs nothing."}</span></span></li>)}</ul>
        {r.ways.some((x) => x.kind === "time") && <p className="small">Moving a visit helps only when they do not have to see this hardware.</p>}
        {r.failed.length > 0 && <details open><summary>Tested, and not enough</summary><ul>{r.failed.map((x) => <li key={x.text}><b>{x.text}.</b> {x.why}</li>)}</ul></details>}
        <p className="small">Each step was tried on the whole week, and none gives another visit or delivery a new fault. {v && (never ? "This planner lets no licence cover a country under a policy of denial." : "A change to a licence takes weeks, so it is not offered here.")}</p>
      </>}
      {v && during.length > 0 && <><h3>Who is cleared for what is out at that time</h3>
        <div className="scroll"><table><thead><tr><th>Visitor</th><th>Citizenships and residence, oldest first</th>{during.map((x) => <th key={x.id}>{x.name}, {x.law} {x.category}</th>)}</tr></thead>
          <tbody>{v.who.map((id) => { const p = w.people.find((x) => x.id === id)!; return <tr key={id}><td data-l="Visitor">{p.name}</td><td data-l="Citizenships and residence">{p.checked ? p.countries.join(", ") || "none entered" : "status not checked"}</td>{during.map((x) => { const c = cleared(w, p, x, v.to - 1); return <td key={x.id} data-l={`${x.name}, ${x.law} ${x.category}`}><span className={`tag ${c.ok ? "ok" : "bad"}`}>{c.ok ? "Cleared" : "Not cleared"}</span> <span className="small">{c.why}</span></td>; })}</tr>; })}</tbody></table></div>
        <p className="small">For ITAR each citizenship ever held counts, and permanent residence held now. For the EAR the latest one counts.</p></>}
      {i && r.found.length > 0 && <p className="small">Hours of a guard count day and night. A late delivery costs each working hour the crew waits.</p>}
    </section>
  );
}
