import { useEffect, useState } from "react";
import { call } from "./api";
import { Num } from "./Num";
import type { Lever, Plan, Stage } from "./types";

const STAGES: Stage[] = ["attack", "run", "grade", "write"];

export function People({ plan, kept, change }: { plan: Plan; kept: number | null; change: (p: Plan) => void }) {
  const [rows, setRows] = useState<Lever[] | null>(null);
  const [state, setState] = useState("");
  const latest = JSON.stringify(plan);
  useEffect(() => { setRows(null); setState(""); }, [latest]);
  const ask = async () => {
    setState("Planning five times over…");
    try { setRows((await call<{ levers: Lever[] }>("levers", { plan })).levers); setState(""); } catch (e) { setState((e as Error).message); }
  };
  return (
    <section>
      <h2>People and hours per week</h2>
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
        <div className="scroll"><table>
          <thead><tr><th>Add</th><th>Reports on time</th><th>What it buys</th><th>First build then</th></tr></thead>
          <tbody>{rows.map((l) => (
            <tr key={l.id}>
              <td>{l.label}</td><td>{l.kept} of {plan.engagements.length}</td>
              <td>{l.gained.length ? <b>Also keeps {l.gained.join(", ")}.</b> : "No further report."}{l.lost.length > 0 && ` Gives up ${l.lost.join(", ")}.`}{l.more > 0 && ` ${l.more} more scenarios by their dates.`}</td>
              <td>{l.first ?? "none"}</td>
            </tr>))}
          </tbody>
        </table></div>
      )}
      {rows && kept !== null && <p className="hint">Each row is a full new search with that one change. Compare with the best order, not with your own.</p>}
    </section>
  );
}
