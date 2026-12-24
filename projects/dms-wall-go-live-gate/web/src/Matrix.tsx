import type { Picked } from "./App";
import type { Report } from "./types";
import { cellText, look, peopleByTrouble } from "./view";

const ROWS = 60;

export function Matrix({ report, picked, onPick }: { report: Report; picked?: Picked; onPick: (p: Picked) => void }) {
  const people = peopleByTrouble(report);
  const workspaceOf = (doc?: string) => report.workspaces.find((w) => picked && report.cells[`${picked.person}|${w.id}`]?.docs.includes(doc ?? ""))?.id;
  const on = workspaceOf(picked?.doc);
  return (
    <section className="panel">
      <h2>Who finds what</h2>
      <p className="hint">
        <i className="key breach" /> finds a document the DMS bars <i className="key missing" /> may open it, but the library does not show it <i className="key walled" /> walled off, and the library agrees. Select a red or yellow cell to see where the two sides part.
      </p>
      <div className="scroll">
        <table className="matrix">
          <thead>
            <tr>
              <th scope="col">Person</th>
              {report.workspaces.map((w) => (
                <th key={w.id} scope="col">
                  {w.id}<small>{w.name}</small>
                  {w.walls.map((x) => <em key={x}>wall {x}</em>)}
                  {!w.in_scope && <em className="out">not in the launch</em>}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {people.slice(0, ROWS).map((p) => (
              <tr key={p.id}>
                <th scope="row">{p.name}<small>{p.id}</small></th>
                {report.workspaces.map((w) => {
                  const c = report.cells[`${p.id}|${w.id}`];
                  const kind = look(c);
                  if (!w.in_scope && !c.breach) return <td key={w.id} className="none"><span>out</span></td>;
                  const lines = cellText(c).map((t) => <span key={t}>{t}</span>);
                  return (
                    <td key={w.id} className={kind}>
                      {c.docs.length ? (
                        <button aria-pressed={picked?.person === p.id && on === w.id} aria-label={`${p.name}, ${w.id}: ${cellText(c).join(", ")}`}
                          onClick={() => onPick({ person: p.id, doc: c.docs[0], docs: c.docs })}>{lines}</button>
                      ) : lines}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {people.length > ROWS && <p className="hint">Showing the {ROWS} people with the most trouble, of {people.length}.</p>}
    </section>
  );
}

export function Findings({ report, onPick }: { report: Report; onPick: (p: Picked) => void }) {
  if (!report.findings.length) return null;
  return (
    <section className="panel">
      <h2>Why the two sides differ</h2>
      <ul className="findings">
        {report.findings.map((f) => (
          <li key={f.kind + f.causes.map((c) => c.id).join()} className={f.kind}>
            <strong>{f.pairs}</strong>
            <div>
              <b>{f.causes.map((c) => c.title).join(" + ")}</b>
              <span>{f.causes.map((c) => c.why).join(" ")}</span>
              <small>{f.kind === "breach" ? "Breaches" : "Missing"}: {f.people} {f.people === 1 ? "person" : "people"}, {f.docs} {f.docs === 1 ? "document" : "documents"}, {f.workspaces.join(", ")}</small>
            </div>
            <button className="quiet" onClick={() => onPick({ ...f.example, docs: [f.example.doc] })}>Show an example</button>
          </li>
        ))}
      </ul>
    </section>
  );
}
