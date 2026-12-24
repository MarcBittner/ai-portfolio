import { whyLate } from "./advise";
import { DAY_NAMES, type Move, type Plan, type Promised } from "./model";
import { dayOr } from "./note";
import type { Result } from "./simulate";
import { Chip, DAY_OPTIONS, Pick } from "./ui";

export function Promises({ plan, moves, result, edit }: { plan: Plan; moves: Move[]; result: Result; edit: (f: (p: Plan) => void) => void }) {
  const set = (id: string, over: Partial<Promised>) => edit((p) => { Object.assign(p.promises.find((x) => x.id === id)!, over); });
  if (!plan.promises.length) return <p>No promises yet. Add one under <a href="#team">Team, promises and the bar</a>.</p>;
  return (
    <ul className="promises">
      {plan.promises.map((p, i) => {
        const r = result.promises[i];
        return (
          <li key={p.id} className={r.kept ? "kept" : "missed"}>
            <div className="p-name">
              <Chip plan={plan} promise={p.id} /><strong>{p.name}</strong>
              {p.kind === "health" && <span className="tag">technical health</span>}
            </div>
            <div className="p-when">
              <label>Promised <Pick label={`${p.name}: promised day`} value={String(p.due)} options={DAY_OPTIONS} onChange={(v) => set(p.id, { due: Number(v) })} /></label>
              <Pick label={`${p.name}: must hold or can move`} value={p.must ? "must" : "can"} options={[["must", "Must hold"], ["can", "Can move"]]}
                onChange={(v) => set(p.id, { must: v === "must" })} />
              <span className="lands">{r.held ? "On hold" : !r.open ? "Nothing left to review" : r.stuck ? "No approver" : <>Lands <b>{dayOr(r.lands)}</b></>}</span>
              <span className={`state ${r.kept ? "ok" : "no"}`}>{r.kept ? "Holds" : r.held ? "Held" : r.stuck ? "Stuck" : "Misses"}</span>
            </div>
            {!r.kept && <p className="why">{whyLate(plan, moves, result, p.id)}</p>}
            {r.kept && r.open > 0 && r.lands === p.due && <p className="why quiet">No slack: it lands on {DAY_NAMES[p.due]} itself.</p>}
          </li>
        );
      })}
    </ul>
  );
}
