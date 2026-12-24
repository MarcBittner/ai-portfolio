import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Num } from "./Num";
import { prototypeCost } from "./view";
import type { Lever, Plan, Stage } from "./types";

const STAGES: Stage[] = ["attack", "run", "grade", "write"];

export function People({ plan, kept, change }: { plan: Plan; kept: number | null; change: (p: Plan) => void }) {
  const [rows, setRows] = useState<Lever[] | null>(null);
  const [state, setState] = useState("");
  const latest = JSON.stringify(plan);
  const current = useRef(latest);
  current.current = latest;
  const lost = prototypeCost(plan);
  useEffect(() => { setRows(null); setState(""); }, [latest]);
  const ask = async () => {
    setState("Planning five times over. This can take a quarter of a minute…");
    const [rows, say] = await call<{ levers: Lever[] }>("levers", { plan }).then((d) => [d.levers, ""] as const, (e: Error) => [null, e.message] as const);
    if (current.current === latest) { setRows(rows); setState(say); }
  };
  return (
    <section>
      <h2>People and hours per week</h2>
      <p className="hint">{lost ? `At the start, people spend part of these hours each week keeping prototypes alive: ${lost}. They get them back once engineering has built the tool.` : "No prototype takes hours in this plan."}</p>
      <div className="row">
        {plan.engineers.map((e, n) => (
          <Num key={n} label={n ? `Engineers joining in week ${e.from_week}` : `Engineers from week ${e.from_week}`} value={e.count} step="1"
            set={(count) => change({ ...plan, engineers: plan.engineers.map((x, k) => (k === n ? { ...x, count } : x)) })} />
        ))}
        {STAGES.map((s) => (
          <Num key={s} label={`${plan.pools[s].who}, hours`} value={plan.pools[s].hours}
            set={(hours) => change({ ...plan, pools: { ...plan.pools, [s]: { ...plan.pools[s], hours } } })} />
        ))}
      </div>
      <button className="quiet" disabled={state.startsWith("Planning")} onClick={ask}>If you could add one thing</button> {state && <span role="status">{state}</span>}
      {rows && (
        <div className="scroll"><table className="cards">
          <thead><tr><th>Add</th><th>Reports on time</th><th>What it buys</th><th>First build then</th></tr></thead>
          <tbody>{rows.map((l) => (
            <tr key={l.id}>
              <td>{l.label}</td><td data-label="Reports on time">{l.kept} of {plan.engagements.length}</td>
              <td className="full-row">{l.gained.length ? <b>Also keeps {l.gained.join(", ")}.</b> : "No further report."}{l.lost.length > 0 && ` Gives up ${l.lost.join(", ")}.`}{l.more > 0 && ` ${l.more} more scenarios by their dates.`}</td>
              <td className="full-row" data-label="First build then">{l.first ?? "none"}</td>
            </tr>))}
          </tbody>
        </table></div>
      )}
      {rows && kept !== null && <p className="hint">Each row plans again from the start with that one change, and is compared with the best order, not with yours.</p>}
    </section>
  );
}
