import { useMemo } from "react";
import { tryFor, type Allowed } from "./model/advise";
import { short } from "./model/calendar";
import type { Change, Plan, Run } from "./model/types";
import { and, causes, days, sayAttempt, sayChange, sayRelease, sayStatus } from "./model/words";

export function Detail({ plan, run, id, allowed, onChange }: {
  plan: Plan; run: Run; id: string; allowed: Allowed; onChange: (c: Change) => void;
}) {
  const w = plan.work.find((x) => x.id === id)!;
  const f = run.fates.get(id)!;
  const why = causes(plan, run, w);
  const waited = why.reduce((n, c) => n + c.count, 0);
  const trouble = f.missed || f.arrives === null;
  const tries = useMemo(() => (trouble ? tryFor(plan, id, allowed) : []), [plan, id, allowed, trouble]);
  const helping = tries.filter((t) => t.helps);
  const offer = f.missed && !w.fixed && f.arrives !== null ? run.days[f.arrives] : null;

  return (
    <aside id="detail" className="detail" aria-label={`Details of ${w.id}`}>
      <h3>{w.id}: {w.title}</h3>
      <p className="sub">{w.customer ? `${w.customer}. ` : ""}{w.owner} writes it, {days(w.days)} left and {days(w.review)} of approval.</p>
      <h4>What it waits for</h4>
      {waited === 0 ? <p>Nobody. It is worked on every day until it merges.</p> : (
        <ul className="why">{why.map((c) => <li key={c.text}><b>{days(c.count)}</b><span>{c.text}</span></li>)}</ul>
      )}
      <p>{sayRelease(plan, run, w)}</p>
      {trouble && (
        <>
          <h4>Obvious fixes, tried one at a time</h4>
          <div className="scroll">
            <table>
              <tbody>
                {tries.map((t) => (
                  <tr key={JSON.stringify(t.change)}>
                    <td>{sayChange(t.change, plan, true)}</td>
                    <td className={t.helps ? "ok" : "late"}>{sayAttempt(plan, w, t)}{t.breaks.length > 0 && <small>makes {and(t.breaks)} late</small>}</td>
                    <td><button onClick={() => onChange(t.change)}>Try it</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!tries.length && <p>There is nothing to try with the changes you allow below.</p>}
          {tries.length > 0 && !helping.length && <p>None of them saves {w.due ? "the date" : "it"}.</p>}
          {offer && (
            <p className="offer">
              If the date is not saved, call {w.customer} today and offer {short(offer)}.{" "}
              <button onClick={() => onChange({ type: "redate", id, due: offer })}>They agreed to {short(offer)}</button>
            </p>
          )}
          {w.fixed && <p className="offer">This date cannot move, so a call does not solve it. The people or the order have to change.</p>}
        </>
      )}
      {!f.missed && w.due && <p className="ok">Arrives {sayStatus(run, w)}.</p>}
    </aside>
  );
}
