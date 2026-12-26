import { type Quarter, SKILLS, capacity, isWork, used } from "./plan";
import { money, sayEffect } from "./view";

export function WorkList({ q, chosen, plan, set }: { q: Quarter; chosen: string[]; plan: string[]; set: (ids: string[]) => void }) {
  const have = capacity(q), need = used(q, chosen);
  const toggle = (id: string) => set(chosen.includes(id) ? chosen.filter((x) => x !== id) : [...chosen, id]);
  const part = (title: string, items: Quarter["items"]) => items.length > 0 && (
    <tbody><tr className="part"><th colSpan={8}>{title}</th></tr>{items.map((i) => (
      <tr key={i.id}>
        <td><label className="tick"><input type="checkbox" checked={chosen.includes(i.id)} onChange={() => toggle(i.id)} /><span>{i.name}
          {i.signed && <em>signed contract</em>}{isWork(i) && <small>{sayEffect(i.effect)}</small>}</span></label></td>
        <td data-l="Revenue" className={i.value ? "" : "none"}>{i.value ? money(i.value) : "–"}</td><td data-l="Cost" className={i.cost ? "" : "none"}>{i.cost ? money(i.cost) : "–"}</td>
        {SKILLS.map((s) => <td key={s} data-l={`${s === "qa" ? "QA" : s} weeks`} className={i.weeks[s] ? "" : "none"}>{i.weeks[s] || "–"}</td>)}
        <td data-l="In the best plan">{plan.includes(i.id) ? "yes" : "no"}</td>
      </tr>
    ))}</tbody>
  );
  return (
    <section>
      <h2>What the team works on this quarter</h2>
      <p>Tick and untick. The times above and the weeks below follow.</p>
      <div className="weeks">{SKILLS.map((s) => {
        const over = need[s] > have[s] + 1e-9;
        return (
          <div key={s} className={over ? "over" : ""}><span><b>{s === "qa" ? "QA" : s}</b> {need[s]} of {Math.round(have[s] * 10) / 10} weeks{over && ", too much"}</span>
            <div className="track"><i style={{ width: `${have[s] ? Math.min(100, (100 * need[s]) / have[s]) : need[s] ? 100 : 0}%` }} /></div></div>
        );
      })}</div>
      <div className="scroll"><table className="wide">
        <thead><tr><th>Work</th><th>Revenue</th><th>Cost</th>{SKILLS.map((s) => <th key={s}>{s === "qa" ? "QA" : s} weeks</th>)}<th>In the best plan</th></tr></thead>
        {part("Features", q.items.filter((i) => !isWork(i)))}
        {part("Work on the alert platform", q.items.filter(isWork))}
      </table></div>
      <p className="hint">Order of the best plan: fewest days that break the promise, then signed contracts, then revenue less cost, then the least work.</p>
    </section>
  );
}
