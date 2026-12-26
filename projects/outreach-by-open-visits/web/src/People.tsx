import { useState } from "react";
import type { Board } from "./api.ts";
import { count } from "./words.ts";

const GROUPS = { now: "Text now", wait: "Can wait", not: "May not be texted" } as const;
type Group = keyof typeof GROUPS;

export function People({ board }: { board: Board }) {
  const [group, setGroup] = useState<Group>("now");
  const [all, setAll] = useState(false);
  const rows = board.people.filter((p) => p.status === group), shown = all ? rows : rows.slice(0, 10);
  return (
    <section>
      <h2>Who gets a text, and why</h2>
      <p className="acts">{(Object.keys(GROUPS) as Group[]).map((g) => <button key={g} aria-pressed={group === g} className={group === g ? "pick on" : "pick"} onClick={() => { setGroup(g); setAll(false); }}>
        {GROUPS[g]} {board.people.filter((p) => p.status === g).length}</button>)}</p>
      {rows.length ? <div className="scroll"><table className="people">
        <thead><tr><th>Homeowner</th><th>Reason</th><th className="n">Worth</th><th className="n">Waiting</th><th className="why">Why</th></tr></thead>
        <tbody>{shown.map((p) => <tr key={p.id}><td><b>{p.name}</b></td><td>{p.trade}, {p.reason}</td><td className="n">${p.value_usd.toLocaleString("en-US")}</td><td className="n">{count(p.days_waiting, "day")}</td><td>{p.why}</td></tr>)}</tbody>
      </table></div> : <p className="soft">{group === "now" && board.pending ? "Nobody, until the answers to the last texts are in." : "Nobody."}</p>}
      {shown.length < rows.length && <button className="link" onClick={() => setAll(true)}>Show all {rows.length}</button>}
    </section>
  );
}
