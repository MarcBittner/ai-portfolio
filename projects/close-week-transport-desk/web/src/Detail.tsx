import { costText, day, harm, nightOf } from "./logic";
import type { Transport } from "./types";
import { Badge, Field } from "./ui";
import { Moves, type PageProps } from "./Week";

const STATES = { live: "live today", new: "in the plan or this one", carried: "comes along unasked", undone: "lost" };

export function Detail({ id, desk, review, busy, commit, run }: PageProps & { id: string }) {
  const t = desk.queue.find((x) => x.id === id), row = review.transports.find((x) => x.id === id);
  if (!t || !row) return <><h1>This transport is not in the queue</h1><p>It was removed, or the sample was reset. <a href="#/">Back to the week</a></p></>;
  const titles = new Map([...desk.production, ...desk.queue].map((x) => [x.id, x.title]));
  const title = (x: string) => titles.get(x) ?? x;
  const own = review.moves.filter((m) => m.into.includes(id));
  const save = (patch: Partial<Transport>, what: string) =>
    commit((now) => ({ ...now, queue: now.queue.map((x) => (x.id === id ? { ...x, ...patch } : x)) }), `${t.title}: ${what}`);
  const a = row.production, waits = row.window === 3;

  return (
    <>
      <p><a href="#/">Back to the week</a></p>
      <h1>{t.title}</h1>
      <p className="lead"><Badge row={row} calendar={desk.calendar} /> <span className="muted">{t.id}, released {day(t.released)} by {t.developer}</span></p>
      <p className="lead">{row.why}{row.cost > 0 && <> Waiting costs {costText(t, row, desk.calendar)}.</>}</p>
      {row.release_again.length > 0 && <p className="note">Release it again before its import: {row.release_again.join(", ")} is newer in production.</p>}

        <section className="card">
          <h2>{waits ? "If you import it anyway on" : "What production holds after"} {nightOf(desk.calendar, a.window)}</h2>
          {a.problems.length ? <ul className="harms">{a.problems.map((p, i) => <li key={i}>{harm(p, title)}</li>)}</ul>
            : <p>{waits ? "No object would hold a wrong version. It waits for the reason above." : "No change that waits comes along, and no live change is lost."}</p>}
          <div className="scroll"><table className="objects">
            <thead><tr><th>Object</th><th>In production now</th><th>After that import</th></tr></thead>
            <tbody>{a.objects.map((o) => (
              <tr key={o.object}>
                <th scope="row">{o.object}{o.used_only && <small>used, not changed</small>}</th>
                <td data-l="In production now">{o.now.length ? o.now.map((x) => <span className="chip live" key={x} title={title(x)}>{x}</span>) : <span className="muted">not there</span>}</td>
                <td data-l="After that import">{o.then.length ? o.then.map((x) => <span className={`chip ${x.state}`} key={x.id} title={title(x.id)}>{x.id}</span>) : <span className="muted">not there</span>}</td>
              </tr>
            ))}</tbody>
          </table></div>
          <p className="key">{(["live", "new", "carried", "undone"] as const).map((s) => <span key={s}><span className={`chip ${s}`}>ID</span> {STATES[s]}</span>)}</p>
        </section>

      {waits && (
        <section className="card">
          <h2>Ways to get it in</h2>
          {own.length ? <Moves desk={desk} list={own} busy={busy} run={run} />
            : <p>{t.test === "failed" ? "None. A failed test gets no way around it. Set Test to passed once it is." : "No single step gets it in at a lower total cost."}</p>}
        </section>
      )}

      <section className="card">
        <h2>What the plan knows about it</h2>
        <div className="form">
          <label><span>Test</span>
            <select value={t.test} disabled={busy} onChange={(e) => void save({ test: e.target.value as Transport["test"] }, `test ${e.target.value}`)}>
              <option value="passed">passed</option><option value="open">open</option><option value="failed">failed</option>
            </select></label>
          <Field label="Test due" type="date" value={t.test_due ?? ""} onSave={(v) => save({ test_due: v || null }, "test date changed")} />
          <Field label="Approved by" value={t.approver} onSave={(v) => save({ approver: v }, "approver changed")} />
          <label><span>Release</span>
            <select value={t.clean ? "clean" : "as is"} disabled={busy} onChange={(e) => void save({ clean: e.target.value === "clean" }, e.target.value === "clean" ? "to be released again" : "taken as released")}>
              <option value="as is">as released on {day(t.released)}</option><option value="clean">again, built on production</option>
            </select></label>
          <Field label="Cost if it misses the close, $" type="number" min={0} value={t.miss_cost} onSave={(v) => save({ miss_cost: Number(v) }, "cost changed")} />
          <Field label="Cost for each day it waits, $" type="number" min={0} value={t.day_cost} onSave={(v) => save({ day_cost: Number(v) }, "daily cost changed")} />
          <Field label={`Hours to watch it (${t.watcher})`} type="number" min={0} max={200} value={t.watch_hours} onSave={(v) => save({ watch_hours: Number(v) }, "hours changed")} />
          <Field label={`Hours to release it again (${t.developer})`} type="number" min={0} max={200} value={t.rework_hours} onSave={(v) => save({ rework_hours: Number(v) }, "hours changed")} />
          <label className="check"><input type="checkbox" checked={t.in_close} disabled={busy} onChange={(e) => void save({ in_close: e.target.checked }, e.target.checked ? "runs in the close" : "does not run in the close")} /> Runs in the close</label>
        </div>
        <p className="muted">Changes: {t.objects.join(", ")}.{t.uses.length > 0 && ` Uses: ${t.uses.join(", ")}.`}</p>
      </section>
    </>
  );
}
