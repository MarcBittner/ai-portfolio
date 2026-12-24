import { day, harm, money, nightOf } from "./logic";
import type { Desk, Move, Review } from "./types";
import { Badge, Field } from "./ui";

export type Commit = (edit: (now: Desk) => Desk | Promise<Desk>, what: string) => Promise<string | null>;
export interface PageProps { desk: Desk; review: Review; busy: boolean; commit: Commit; run: (m: Move) => void }

export function Moves({ desk, list, busy, run }: { desk: Desk; list: Move[]; busy: boolean; run: (m: Move) => void }) {
  const title = (id: string) => desk.queue.find((t) => t.id === id)?.title ?? id;
  return (
    <ol className="moves">{list.map((m, i) => (
      <li key={m.kind + m.id + JSON.stringify(m.relief)}>
        <div>
          <b>{m.text}</b>
          <p>{m.into.length > 0 && <>Gets in: {m.into.map(title).join("; ")}. </>}
            {m.hours > 0 && <>Takes {m.hours} h of {m.who}. </>}
            {m.out.length > 0 && <strong className="push">Pushes out: {m.out.map(title).join("; ")}.</strong>}</p>
        </div>
        <span className="saves">saves {money(m.saves)}</span>
        <button className={i ? "" : "primary"} disabled={busy} onClick={() => run(m)}>Add to plan</button>
      </li>
    ))}</ol>
  );
}

export function Week({ desk, review, busy, commit, run }: PageProps) {
  const byId = new Map(desk.queue.map((t) => [t.id, t]));
  const titles = new Map([...desk.production, ...desk.queue].map((t) => [t.id, t.title]));
  const c = desk.calendar;
  const going = review.transports.filter((t) => t.window < 3).length;
  const waiting = review.transports.filter((t) => t.window === 3);
  const worst = [...waiting].sort((a, b) => b.cost - a.cost).find((t) => t.production.problems.length);
  const setDate = (key: keyof typeof c, label: string) => (v: string) =>
    commit((now) => ({ ...now, calendar: { ...now.calendar, [key]: key === "nights" ? Number(v) : v } }), `${label} changed`);

  return (
    <>
      <h1>Which transports go to production before the books close?</h1>
      <p className="lead">For the manager of an SAP finance team. The freeze starts {day(c.freeze)}. Of {desk.queue.length} transports, <b>{going} can go</b> and <b>{waiting.length} {waiting.length === 1 ? "waits" : "wait"}</b>.
        Waiting costs <b>{money(review.cost)}</b>, added up from the estimates on each transport.</p>

      {worst && (
        <section className="card trap">
          <div><small>The costliest trap</small><h2>{byId.get(worst.id)!.title}</h2>
            <p>{harm(worst.production.problems.find((p) => p.by === worst.id) ?? worst.production.problems[0], (x) => titles.get(x) ?? x)}</p></div>
          <a className="button next" href={`#/t/${encodeURIComponent(worst.id)}`}>See what it would break</a>
        </section>
      )}

      <section className="card">
        <h2>What would help most</h2>
        {review.moves.length ? <Moves desk={desk} list={review.moves.slice(0, 4)} busy={busy} run={run} />
          : <p>No single step gets more in before the freeze. {waiting.length ? "What still waits is untested, or costs less than what goes in." : "Nothing is waiting."}</p>}
      </section>

      <div className="columns">
        <div>
          {[1, 2, 3].map((w) => {
            const rows = review.transports.filter((t) => t.window === w).sort((a, b) => (w === 3 ? b.cost - a.cost : 0));
            const name = w === 3 ? `After the close, from ${day(c.reopen)}` : `${w === 1 ? "First" : "Second"} import, ${nightOf(c, w)}`;
            return (
              <section className="group" key={w}>
                <h2>{name} <small>{rows.length || "none"}</small></h2>
                {rows.length > 0 && <div className="scroll"><table className="queue">
                  <thead><tr><th>Transport</th><th>Decision and reason</th><th className="r">Waiting costs</th></tr></thead>
                  <tbody>{rows.map((t) => (
                    <tr key={t.id}>
                      <td><a href={`#/t/${encodeURIComponent(t.id)}`}>{byId.get(t.id)!.title}</a><small>{t.id}</small></td>
                      <td><Badge row={t} calendar={c} /> <span>{t.why}</span></td>
                      <td className="r" data-l="Waiting costs">{t.cost ? money(t.cost) : "0"}</td>
                    </tr>
                  ))}</tbody>
                </table></div>}
              </section>
            );
          })}
          <p className="muted">{review.problems === 0 && going > 0 && "Checked by replaying the imports: no change that waits goes along, no live change is lost. "}
            {!review.exact && "This queue is too tangled to try every combination, so a cheaper plan may exist."}</p>
        </div>
        <aside className="card">
          <h2>Hours this plan takes</h2>
          {review.team.map((p) => {
            const person = desk.team.find((x) => x.name === p.name)!;
            return (
              <div className="person" key={p.name}>
                <div className="line"><b>{p.name}</b><span>{p.used} of {p.free} h</span></div>
                <div className={`meter ${p.used >= p.free && p.used ? "full" : ""}`}><i style={{ width: `${p.free ? Math.min(100, (100 * p.used) / p.free) : 0}%` }} /></div>
                <Field label={`${person.hours} h, less ${person.close_hours} h close work, less incidents`} type="number" min={0} max={200} value={person.incident_hours}
                  onSave={(v) => commit((now) => ({ ...now, team: now.team.map((x) => (x.name === p.name ? { ...x, incident_hours: Number(v) } : x)) }), `${p.name}: incident hours changed to ${v}`)} />
              </div>
            );
          })}
          <h2>Dates</h2>
          <Field label="First import" type="date" value={c.first} onSave={setDate("first", "First import")} />
          <Field label="Second import" type="date" value={c.second} onSave={setDate("second", "Second import")} />
          <Field label="Freeze" type="date" value={c.freeze} onSave={setDate("freeze", "Freeze")} />
          <Field label="Reopens" type="date" value={c.reopen} onSave={setDate("reopen", "Reopening")} />
          <Field label="Night runs a close program needs" type="number" min={0} max={10} value={c.nights} onSave={setDate("nights", "Night runs")} />
        </aside>
      </div>
    </>
  );
}
