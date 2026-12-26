import { bits } from "./engine.ts";
import { reveal } from "./reveal.ts";
import type { Plan, Survey, Workspace } from "./types.ts";
import { blocker, whyWaits } from "./words.ts";

interface Props {
  ws: Workspace; s: Survey; plan: Plan; must: string[]; toggle: (id: string) => void;
  open: string | null; setOpen: (key: string) => void;
}

/** The branches as tracks into main: a track that merges reaches the line on the right, a held one stops before it. */
export function Board({ ws, s, plan, must, toggle, open, setOpen }: Props) {
  return (
    <section aria-label="Agent branches" className="board">
      <div className="boardhead"><h2>Agent branches</h2><span>main</span></div>
      {ws.branches.map((b, i) => {
        const goes = !!(plan.mask & (1 << i)), fault = s.faults[i], p = s.proofs[i];
        const c = blocker(s, plan, i);
        const key = fault ? `own-${b.id}` : c ? `clash-${c.mask}` : null;
        return (
          <article key={b.id} className={goes ? "row goes" : "row waits"}>
            <div className="what">
              <h3>{b.name}{b.version > 1 && <span className="v"> version {b.version}</span>}</h3>
              <p>{b.ticket}</p>
              <p className={fault ? "own bad" : "own"}>
                {fault?.kind === "red" ? "Red on its own" : fault ? "Its own checks pass, but prove nothing"
                  : p.starts
                    ? `Its own checks pass. Without the change, ${p.red} of ${p.all} ${p.red === 1 ? "fails" : "fail"}.`
                    : "Its own checks pass. Without the change they cannot start."}
              </p>
            </div>
            <label className="must"><input type="checkbox" checked={must.includes(b.id)} onChange={() => toggle(b.id)} />
              <span>Must go today<span className="sr"> {b.name}</span></span></label>
            <div className="track">
              <span className="line" aria-hidden="true" />
              <span className="verdict">{goes ? "Merge today" : fault ? "Send back" : "Hold"}</span>
            </div>
            {!goes && <p className="why">{plan.possible || fault ? whyWaits(ws, s, plan, i) : "Waits until your marks fit together."}{" "}
              {key && (plan.possible || fault) && <button className="link" aria-expanded={open === key} onClick={() => { setOpen(key); reveal(); }}>Show it<span className="sr"> for {b.name}</span></button>}</p>}
          </article>
        );
      })}
      <span className="sr">{bits(plan.mask).length} branches go today.</span>
    </section>
  );
}
