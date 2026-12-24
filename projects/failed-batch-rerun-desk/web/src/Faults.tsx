import { GROUPS, ORDER } from "./core/triage";
import type { Item } from "./core/types";
import { num } from "./text";

const DO: Record<string, string> = { send: "Send", lookup: "Look up", done: "Leave", person: "Person", held: "Hold" };

export function Faults({ items }: { items: Item[] }) {
  const groups = ORDER.map((g) => ({ id: g, ...GROUPS[g], list: items.filter((i) => i.group === g) })).filter((g) => g.list.length);
  return (
    <section>
      <h2>Why each record failed, and what to do</h2>
      <p>Press a line to see its records.</p>
      <ul className="faults">{groups.map((g) => (
        <li key={g.id}><details>
          <summary>
            <span className={`do ${g.action}`}>{DO[g.action]}</span><b className="n">{num(g.list.length)}</b>
            <span className="what"><b>{g.title}</b><span>{g.means} {g.does}</span></span>
          </summary>
          <div className="scroll"><table>
            <thead><tr><th>Record</th><th>Kind</th><th>Parent</th><th>External ID sent</th><th>Tries</th><th>What came back</th></tr></thead>
            <tbody>{g.list.slice(0, 25).map((i) => <tr key={i.key}>
              <td className="mono">{i.key}</td><td>{i.record}</td><td className="mono">{i.parent || "none"}</td><td>{i.keySent ? "yes" : "no"}</td><td>{i.attempts}</td>
              <td><span className="mono">{i.status || ""} {i.code}</span> {i.message}{i.reason && <> <b>{i.reason}</b></>}</td></tr>)}</tbody>
          </table></div>
          {g.list.length > 25 && <p className="note">The first 25 of {num(g.list.length)}.</p>}
        </details></li>))}</ul>
    </section>
  );
}
