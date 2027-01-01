import type { Cell, Report } from "./core/rehearse.ts";
import { count } from "./core/rehearse.ts";
import type { Failure } from "./core/types.ts";

function CellView({ cell, untouched }: { cell: Cell; untouched: boolean }) {
  if (cell.state === "absent") return <span className={cell.blocked ? "bad" : "quiet"}>not running{cell.blocked && <small>new pods do not start</small>}</span>;
  const n = cell.failures.length;
  return (
    <span className={cell.state === "broken" ? "bad" : cell.state === "ok" ? "fine" : "quiet"}>
      {untouched ? "unchanged" : cell.runs.join(" and ")}
      <small>{cell.state === "broken" ? `${count(n, "statement")} ${n === 1 ? "fails" : "fail"}` : cell.state === "ok" ? "SQL works" : "no SQL listed"}{cell.blocked ? ", new pods do not start" : ""}</small>
    </span>
  );
}

function Failures({ list }: { list: Failure[] }) {
  return (
    <ul className="failures">
      {list.map((f) => (
        <li key={`${f.workload} ${f.query} ${f.release} ${f.error}`}>
          <b>{f.workload}</b>: {f.query}
          <code className="sql">{f.sql}</code>
          <span className="bad">PostgreSQL: {f.error}</span>
        </li>
      ))}
    </ul>
  );
}

export function Steps({ report: r, selected, onSelect }: { report: Report; selected: number; onSelect: (i: number) => void }) {
  const k = Math.min(selected, r.steps.length - 1);
  const s = r.steps[k];
  const live = s.cells.flatMap((c, i) => (c.state === "broken" ? [r.workloads[i]] : []));
  const causes = r.findings.filter((f) => f.kind === "stop" && f.step === k);
  return (
    <section id="steps">
      <h2>The sync, step by step</h2>
      <p className="lead">Argo CD applies one wave, waits until it is healthy, then starts the next. Press a step to see what fails.</p>
      <p className="small swipe">Swipe the table sideways to see each workload.</p>
      <div className="scroll">
        <table className="steps">
          <thead>
            <tr>
              <th scope="col">Step</th>
              <th scope="col">Arrives?</th>
              <th scope="col">If it ends here, can {r.from} come back?</th>
              {r.workloads.map((w) => <th scope="col" key={w}>{w}</th>)}
            </tr>
          </thead>
          <tbody>
            {r.steps.map((x, i) => {
              const off = x.arrival === "not reached";
              return (
                <tr key={x.label} className={`${i === k ? "on" : ""} ${off ? "off" : ""}`} onClick={() => onSelect(i)}>
                  <th scope="row">
                    <button type="button" className="link" aria-pressed={i === k}>{x.label}</button>
                    {x.migrates && <small>runs the migration</small>}
                  </th>
                  <td>{off ? <span className="quiet">not reached</span> : x.arrival === "stops" ? <span className="bad">Stops here</span> : <span className="fine">Yes</span>}</td>
                  <td>
                    {off ? <span className="quiet">–</span> : x.back.ok ? (x.back.proven ? <span className="fine">Yes</span> : <span className="bad">Not proven</span>) : (
                      <span className="bad">
                        No
                        <small>
                          {[x.back.failures.length ? `${count(x.back.failures.length, "statement")} fail${x.back.failures.length === 1 ? "s" : ""}` : "",
                            x.back.lost.length ? "data gone" : "", x.back.missingImages.length ? "old image gone" : ""].filter(Boolean).join(", ")}
                        </small>
                      </span>
                    )}
                  </td>
                  {x.cells.map((c, j) => <td key={r.workloads[j]}>{off ? <span className="quiet">–</span> : <CellView cell={c} untouched={r.untouched.includes(r.workloads[j])} />}</td>)}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="detail" aria-live="polite">
        <h3>{s.label}{s.arrival === "not reached" ? ": not reached, shown as if nothing had stopped the sync" : ""}</h3>
        <p className="small">Applies {s.applies.join(", ")}.</p>
        {causes.map((f) => <p key={f.title}><span className="bad">Stops:</span> {f.object}: {f.title}. {f.why}</p>)}
        {live.length > 0 && <p><span className="bad">Failing while this step runs:</span> {live.join(", ")}.</p>}
        {s.back.ok && !s.back.proven ? (
          <p><span className="bad">It is not proven that {r.from} can come back from here.</span> List its SQL under Old SQL, and the images the destination holds under Destination.</p>
        ) : s.back.ok ? (
          <p><span className="fine">{r.from} can come back from here.</span> Its images can be pulled, its listed SQL works, and no data is gone.</p>
        ) : (
          <>
            <p><b>Going back to {r.from} from here:</b></p>
            {s.back.missingImages.length > 0 && <p><span className="bad">{s.back.missingImages.join(", ")}</span> cannot be pulled any more. Copy the old image back and keep it until this release has settled.</p>}
            {s.back.lost.length > 0 && <p><span className="bad">Gone:</span> {s.back.lost.map((l) => `${l.what} (${count(l.rows, "filled sample row")})`).join(", ")}. Only a database restore brings this back.</p>}
            {s.back.failures.length > 0 && <Failures list={s.back.failures} />}
          </>
        )}
      </div>
      {(r.notes.length > 0 || r.unchecked.length > 0) && (
        <div className="notes">
          <h3>What this answer leaves open</h3>
          <ul>
            {r.notes.map((n) => <li key={n}>{n}</li>)}
            {r.unchecked.length > 0 && <li>Not checked: {r.unchecked.join("; ")}.</li>}
          </ul>
        </div>
      )}
      <p className="small">SQL results come from {r.db.engine}, running in this page on your table definitions and sample rows.</p>
    </section>
  );
}
