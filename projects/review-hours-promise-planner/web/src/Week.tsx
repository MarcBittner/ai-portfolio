import { DAY_NAMES, hours, type Plan } from "./model";
import { joined } from "./note";
import type { Block, Result } from "./simulate";
import { Chip, colour } from "./ui";

const KIND: Record<Block["kind"], string> = { review: "read", second: "2nd look", rework: "fix", repair: "flaky test", pair: "pair" };

export function Week({ plan, result, edit }: { plan: Plan; result: Result; edit: (f: (p: Plan) => void) => void }) {
  const promiseOf = (b: Block) => plan.changes.find((c) => c.id === b.ref)?.promise ?? null;
  const toggle = (id: string, d: number) => edit((p) => {
    const x = p.people.find((y) => y.id === id)!;
    x.away = x.away.includes(d) ? x.away.filter((y) => y !== d) : [...x.away, d].sort((a, b) => a - b);
  });
  return (
    <>
      <div className="legend">
        {plan.promises.map((p) => <span key={p.id}><Chip plan={plan} promise={p.id} />{p.name}</span>)}
        <span><Chip plan={plan} promise={null} />not promised</span>
      </div>
      <div className="scroll">
        <table className="week">
          <thead><tr><th scope="col">Review hours</th>{DAY_NAMES.map((d) => <th key={d} scope="col">{d}</th>)}</tr></thead>
          <tbody>
            {plan.people.map((p) => {
              const mine = result.blocks.filter((b) => b.person === p.id);
              const used = mine.filter((b) => b.day < 5).reduce((s, b) => s + b.minutes, 0);
              const have = [0, 1, 2, 3, 4].filter((d) => !p.away.includes(d)).length * p.minutes;
              return (
                <tr key={p.id}>
                  <th scope="row">
                    <b>{p.name}</b>
                    <span className={have > 0 && used >= have * 0.95 ? "full" : ""}>{hours(used)} of {hours(have)} this week</span>
                    <small>{p.owns.length ? `approves ${joined(p.owns)}` : "approves nothing yet"}</small>
                  </th>
                  {DAY_NAMES.map((d, day) => {
                    const away = p.away.includes(day);
                    return (
                      <td key={d} className={away ? "away" : ""}>
                        {mine.filter((b) => b.day === day).map((b, i) => (
                          <div key={i} className={`block ${b.kind}`} style={{ borderLeftColor: b.kind === "repair" || b.kind === "pair" ? "var(--ink)" : colour(plan, promiseOf(b)) }}>
                            <b>{b.kind === "repair" || b.kind === "pair" ? plan.repairs.find((r) => r.id === b.ref)?.area ?? b.ref : `#${b.ref}`}</b> {KIND[b.kind]} {hours(b.minutes)}
                          </div>
                        ))}
                        <button className="day" aria-pressed={away} aria-label={`${p.name} away ${d}`} onClick={() => toggle(p.id, day)}>{away ? "Away" : "Set away"}</button>
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
