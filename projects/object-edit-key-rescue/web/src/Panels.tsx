import { useEffect, useState } from "react";
import type { Plan, Property, Side } from "./api";
import { FATE, keyWords, landing, name, plural, when } from "./view";

export function EditTable({ plan }: { plan: Plan }) {
  const [all, setAll] = useState(false);
  const rescued = !!plan.tried_key?.ok;
  const rows = all ? plan.edits : plan.edits.slice(0, 7);
  return (
    <section>
      <h2>1. Where each edit lands</h2>
      <p>Each edit is read against the build that was live when it was made. That build says which object the person was looking at.</p>
      <div className="scroll"><table className="edits">
        <thead><tr><th>Edit</th><th>Made on</th><th>The live app shows it on</th><th>{rescued ? "Merged as it is now" : "After the merge"}</th>{rescued && <th>With the new key</th>}</tr></thead>
        <tbody>{rows.map((e) => (
          <tr key={e.edit_id}>
            <td data-l="Edit"><b>{e.property}: {e.value}</b><small>{e.edited_by}, {when(e.edited_at)}, key {e.key}</small></td>
            <td data-l="Made on">{name(e.made_on) || "unknown"}</td>
            <td data-l="Live app" className={e.today}>{landing(e, "today")}</td>
            <td data-l="After merge" className={rescued ? "" : e.merge}>{landing(e, "merge")}</td>
            {rescued && <td data-l="New key" className={e.fate === "move" || e.fate === "caught_up" ? "right" : e.fate === "dropped" ? "wrong" : ""}><b>{FATE[e.fate]}</b><small>{e.why || "On the object it was made on."}</small></td>}
          </tr>))}</tbody>
      </table></div>
      {plan.edits.length > 7 && <button onClick={() => setAll(!all)}>{all ? "Show the first 7" : `Show all ${plan.edits.length} edits`}</button>}
    </section>);
}

export function KeyPanel({ plan, columns, choose }: { plan: Plan; columns: string[]; choose: (c: string[]) => void }) {
  const [pick, setPick] = useState(columns);
  useEffect(() => setPick(columns), [columns]);
  const { best, old, tried } = plan.search;
  const toggle = (c: string) => setPick((p) => (p.includes(c) ? p.filter((x) => x !== c) : [...p, c]));
  return (
    <section>
      <h2>2. A key that names the same object in each build</h2>
      <div className="cards">
        <div className={old.ok ? "card right" : "card wrong"}><h3>{plan.old_key}, the key today</h3><p>{old.ok ? "Holds in these builds." : old.why}</p></div>
        {best && <div className="card right"><h3>{keyWords(best.columns)}</h3>
          <p>Best of {tried} column sets. Unique in all {plan.builds.length} builds, never blank, and {(best.kept * 100).toFixed(1)}% of the objects are found again one build later. The rest left the source.</p></div>}
        {plan.tried_key && !plan.tried_key.ok && <div className="card wrong"><h3>{keyWords(plan.tried_key.columns)}, your try</h3><p>{plan.tried_key.why}</p></div>}
      </div>
      <h3>Try a key of your own</h3>
      <div className="picks">{plan.columns.map((c) => <label key={c}><input type="checkbox" checked={pick.includes(c)} disabled={!pick.includes(c) && pick.length >= 5} onChange={() => toggle(c)} />{c}</label>)}</div>
      <button disabled={!pick.length} onClick={() => choose(plan.columns.filter((c) => pick.includes(c)))}>Try this key</button>
      <p className="fine">Builds compared: {plan.builds.map((b, i) => `${when(b.time)} (${b.rows})${i === plan.builds.length - 1 ? ", the branch" : ""}`).join(", ")}. A key is judged by these builds only. Ask the owner of the source whether another company or system will be added later.</p>
    </section>);
}

function options(p: Property, changedAt: string): { side: Side; title: string; text: string; bad?: boolean }[] {
  const all: { side: Side; title: string; text: string; bad?: boolean }[] = [
    { side: "edit", title: "The edit wins", text: p.newer ? `${plural(p.newer, "newer value")} from the source would stay hidden.` : "No newer value from the source is hidden." },
    { side: "column", title: "The newer one wins, by this column's own change time", text: p.newer ? `${plural(p.newer, "edit gives", "edits give")} way to a newer value.` : "No edit gives way." },
  ];
  if (changedAt) all.splice(1, 0, { side: "row", title: `The newer one wins, by ${changedAt} of the row`, bad: p.row_drops_wrongly > 0,
    text: p.row_drops_wrongly ? `${plural(p.row_drops_wrongly, "edit")} would be dropped although nobody touched ${p.name}. Another column changed.` : "No edit is dropped for a change in another column." });
  return all;
}

export function SidePanel({ plan, wins, choose }: { plan: Plan; wins: Record<string, Side>; choose: (p: string, s: Side) => void }) {
  const inside = plan.properties.filter((p) => p.in_source);
  const only = plan.properties.filter((p) => !p.in_source);
  return (
    <section id="sides">
      <h2>3. Who wins when the source has a value too</h2>
      {inside.map((p) => (
        <fieldset key={p.name}>
          <legend>{p.name}</legend>
          <p>{plural(p.edits, "edit")}: the source left {p.same} alone, took over {p.caught_up} itself and later changed {p.newer} to something else, as seen from build to build.</p>
          {options(p, plan.changed_at).map((o) => (
            <label key={o.side} className={o.bad ? "bad" : ""}>
              <input type="radio" name={"side-" + p.name} checked={(wins[p.name] ?? p.choice) === o.side} onChange={() => choose(p.name, o.side)} />
              <span><b>{o.title}</b>{p.suggested === o.side && <em>suggested</em>}<small>{o.text}</small></span>
            </label>))}
          <p className="fine">{p.why}</p>
          {p.examples.length > 0 && <details><summary>See the {plural(p.examples.length, "edit")} this is about</summary>
            <div className="scroll"><table><thead><tr><th>Object</th><th>Edit</th><th>Source then</th><th>Source now</th><th>What happened</th></tr></thead>
              <tbody>{p.examples.map((x, i) => <tr key={i}><td>{name(x.line)}</td><td>{x.edit}</td><td>{x.was || "blank"}</td><td>{x.now || "blank"}</td><td>{x.kind === "newer" ? "the source changed this value" : "another column changed"}</td></tr>)}</tbody></table></div></details>}
        </fieldset>))}
      {!inside.length && <p>No edit competes with a column of the source.</p>}
      {only.length > 0 && <p>Only the app holds {only.map((p) => p.name).join(" and ")}, so nothing competes with those edits.</p>}
    </section>);
}
