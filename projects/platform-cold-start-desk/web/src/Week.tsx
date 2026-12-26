import type { Answer, Area, Input, Kind, Plan } from "./api";
import { NoWay } from "./App";
import { count, list, money, sameSet } from "./view";

const AREAS: Area[] = ["security", "egress", "registry", "secrets", "discovery"];
const KINDS: Record<Kind, string> = {
  exempt: "Leave one namespace out of a checker", ignore: "Let all pods start when a checker is down", direct: "Let nodes pull past the proxy",
  move: "Pull one image from the outside registry", secret: "Start with a plain Secret", nowait: "Drop an init container",
};

export function Week({ a, input, use }: { a: Answer; input: Input; use: () => void }) {
  const own = a.chosen.length > 0 && !(a.advice && sameSet(a.chosen, a.advice.fixes.map((f) => f.id)));
  const plan = own ? a.mine : a.advice, more = a.loosened;
  return (
    <section id="week">
      <h2>3. This week</h2>
      {!a.loops_now && <p>There is nothing to do here: no loop holds the start.</p>}
      {a.loops_now > 0 && !plan && <NoWay a={a} />}
      {plan && plan.fixes.length > 0 && (
        <>
          <h3>{own ? "The changes you chose" : "The advice"}</h3>
          <Work plan={plan} input={input} />
          {own && a.advice && <p>The advice is {a.advice.days} days of work and {money(a.advice.staff.cost)} for paused projects. <button onClick={use}>Use the advised changes</button></p>}
        </>
      )}
      {a.cut && <p className="fine">There are too many combinations to try them all. This one works, but a cheaper one may exist.</p>}
      {more && a.advice && (
        <div className="box">
          <h3>What your rule costs</h3>
          <p>You ruled out: {list((Object.keys(KINDS) as Kind[]).filter((k) => !input.fixes[k].allowed).map((k) => KINDS[k].toLowerCase()))}. With it, the same result takes {more.days} days instead of {a.advice.days}, and paused projects cost {money(more.staff.cost)} instead of {money(a.advice.staff.cost)}. The price:</p>
          <ul>{more.fixes.filter((f) => !input.fixes[f.kind].allowed).map((f) => <li key={f.id}>{f.gives_up}</li>)}</ul>
        </div>
      )}
    </section>
  );
}

function Work({ plan, input }: { plan: Plan; input: Input }) {
  const crew = plan.staff, tired = input.people.filter((p) => p.nights > input.max_nights);
  return (
    <>
      <div className="scroll"><table>
        <thead><tr><th>Change</th><th>Who</th><th>Days</th><th>What you give up</th></tr></thead>
        <tbody>{plan.fixes.map((f) => <tr key={f.id}><td>{f.title}</td><td data-label="Who">{f.who || <span className="bad">nobody yet</span>}</td><td data-label="Days">{f.days}</td><td data-label="What you give up">{f.gives_up}</td></tr>)}</tbody>
      </table></div>
      <ul>
        {crew.held.length > 0 && <li><b>Hold {list(crew.held)}.</b> It copies these files. Its people are free until the loops are open.</li>}
        {crew.ok && crew.paused.map((n) => <li key={n}><b>Pause {n}</b> for a week, for {money(input.projects.find((p) => p.name === n)?.week_cost ?? 0)}. No cheaper pause gives enough days to people who know the area.</li>)}
        {crew.ok && !crew.paused.length && <li>No other project has to stop.</li>}
        {!crew.ok && <li className="bad"><b>This cannot be staffed in one week.</b> {crew.why_not}</li>}
        {tired.map((p) => <li key={p.name}><b>Leave {p.name} out.</b> Paged on {count(p.nights, "night")} last week, and your limit is {input.max_nights}.</li>)}
        {plan.loops > 0 && <li className="bad">{count(plan.loops, "loop")} still {plan.loops === 1 ? "holds" : "hold"} the start.</li>}
        {!plan.loops && !plan.in_time && <li className="bad">All is back after {plan.minutes} minutes, over your target of {input.target_minutes}. The slowest is {plan.slowest}.</li>}
      </ul>
    </>
  );
}

const num = (v: string) => (v === "" ? 0 : Number(v));

export function Team({ input, change }: { input: Input; change: (x: Partial<Input>) => void }) {
  const person = (i: number, x: Partial<Input["people"][0]>) => change({ people: input.people.map((p, j) => (i === j ? { ...p, ...x } : p)) });
  const project = (i: number, x: Partial<Input["projects"][0]>) => change({ projects: input.projects.map((p, j) => (i === j ? { ...p, ...x } : p)) });
  const rule = (k: Kind, x: Partial<Input["fixes"][Kind]>) => change({ fixes: { ...input.fixes, [k]: { ...input.fixes[k], ...x } } });
  return (
    <section id="team">
      <h2>Your team and your rules</h2>
      <p>Change a number here and the advice above is worked out again.</p>
      <div className="picks">
        <label>Nobody works on this after more than <input type="number" min={0} max={7} value={input.max_nights} onChange={(e) => change({ max_nights: Math.round(num(e.target.value)) })} /> paged nights a week</label>
        <label>All back within <input type="number" min={1} max={1440} defaultValue={input.target_minutes} onChange={(e) => num(e.target.value) > 0 && change({ target_minutes: num(e.target.value) })} /> minutes</label>
      </div>
      <div className="scroll"><table>
        <thead><tr><th>Person</th><th>Knows</th><th>Free days</th><th>Nights paged</th><th>Project</th><th>Days on it</th></tr></thead>
        <tbody>{input.people.map((p, i) => (
          <tr key={i}>
            <td>{p.name}</td>
            <td className="knows" data-label="Knows">{AREAS.map((k) => <label key={k}><input type="checkbox" checked={p.knows.includes(k)} onChange={(e) => person(i, { knows: AREAS.filter((x) => (x === k ? e.target.checked : p.knows.includes(x))) })} /> {k}</label>)}</td>
            <td data-label="Free days"><input aria-label={`Free days of ${p.name}`} type="number" min={0} max={7} step={0.5} defaultValue={p.free} onChange={(e) => person(i, { free: num(e.target.value) })} /></td>
            <td data-label="Nights paged"><input aria-label={`Nights paged of ${p.name}`} type="number" min={0} max={7} defaultValue={p.nights} onChange={(e) => person(i, { nights: Math.round(num(e.target.value)) })} /></td>
            <td data-label="Project"><select aria-label={`Project of ${p.name}`} value={p.project} onChange={(e) => person(i, { project: e.target.value })}><option value="">none</option>{input.projects.map((x) => <option key={x.name}>{x.name}</option>)}</select></td>
            <td data-label="Days on it"><input aria-label={`Project days of ${p.name}`} type="number" min={0} max={7} step={0.5} defaultValue={p.days} onChange={(e) => person(i, { days: num(e.target.value) })} /></td>
          </tr>))}
        </tbody>
      </table></div>
      <div className="two">
        <div className="scroll"><table>
          <thead><tr><th>Project</th><th>Cost of one week's delay</th><th>Copies these files</th></tr></thead>
          <tbody>{input.projects.map((p, i) => (
            <tr key={i}><td>{p.name}</td>
              <td data-label="Cost of one week's delay"><input aria-label={`Cost of a week for ${p.name}`} type="number" min={0} step={1000} defaultValue={p.week_cost} onChange={(e) => project(i, { week_cost: num(e.target.value) })} /></td>
              <td data-label="Copies these files"><input aria-label={`${p.name} copies these files`} type="checkbox" checked={p.copies} onChange={(e) => project(i, { copies: e.target.checked })} /></td></tr>))}
          </tbody>
        </table></div>
        <div className="scroll"><table>
          <thead><tr><th>Kind of change</th><th>Days</th><th>Allowed</th></tr></thead>
          <tbody>{(Object.keys(KINDS) as Kind[]).map((k) => (
            <tr key={k}><td>{KINDS[k]}</td>
              <td data-label="Days"><input aria-label={`Days for: ${KINDS[k]}`} type="number" min={0.5} max={30} step={0.5} defaultValue={input.fixes[k].days} onChange={(e) => num(e.target.value) > 0 && rule(k, { days: num(e.target.value) })} /></td>
              <td data-label="Allowed"><input aria-label={`Allow: ${KINDS[k]}`} type="checkbox" checked={input.fixes[k].allowed} onChange={(e) => rule(k, { allowed: e.target.checked })} /></td></tr>))}
          </tbody>
        </table></div>
      </div>
    </section>
  );
}
