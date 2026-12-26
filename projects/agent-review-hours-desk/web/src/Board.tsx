import type { Answer, Kind } from "./types.ts";

const GROUPS: { kind: Kind; title: [string, string]; text: string }[] = [
  { kind: "wait", title: ["Waits", "Wait"], text: "Needs a person, and nobody who may review it has the time." },
  { kind: "person", title: ["Gets a full human review", "Get a full human review"], text: "At the planned pace, not in a hurry." },
  { kind: "agent", title: ["Goes out on the agent's word", "Go out on the agent's word"], text: "The expected repair is within your limit." },
];

export function Board({ a }: { a: Answer }) {
  return (
    <section id="changes">
      <h2>What happens to each change this week</h2>
      {GROUPS.map((g) => {
        const rows = a.decisions.filter((d) => d.kind === g.kind).sort((x, y) => Number(y.blocks) - Number(x.blocks));
        return (
          <div key={g.kind} className={`group ${g.kind}`}>
            <h3><b>{rows.length}</b> {g.title[rows.length === 1 ? 0 : 1]} <span>{g.text}</span></h3>
            {rows.length > 0 && (
              <ul>
                {rows.map((d) => (
                  <li key={d.id}>
                    <span className="id">{d.id}</span>
                    <span className="what"><b>{d.title}</b><small>{d.area}{d.release && `, ${d.release}`}{d.blocks && <em> blocks the release</em>}</small></span>
                    <span className="who">{d.person ? <><b>{d.person}</b><small>{d.minutes} min</small></> : <small>{d.minutes} min for a full review</small>}</span>
                    <span className="why">{d.why}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        );
      })}
      {!a.exact && <p className="fine">The search ran out of time. This is a good plan, but a better one may exist.</p>}
    </section>
  );
}
