import type { Plan, Terms } from "./types";
import { date, latest, many, month, num, scale, shortDate } from "./view";

type Props = { busy: boolean; plan: Plan; terms: Terms; onTerms: (t: Partial<Terms>) => void };

export function Order({ busy, plan, terms, onTerms }: Props) {
  const x = scale(terms.start, latest(plan.total.off, terms.renewal));
  const stop = (who: string, on: boolean) => onTerms({ stopped: on ? [...terms.stopped, who] : terms.stopped.filter((s) => s !== who) });
  const idle = plan.readers.filter((r) => !r.stopped && !r.in_window);
  return (
    <>
      <section>
        <h2>Move one reader at a time</h2>
        <p>A reader is a report, an app or a team that queries the warehouse. A table that two readers share has to be filled in both warehouses until the second reader has moved. {plan.exact ? "This order was chosen from all possible orders" : "With this many readers the next best step was taken each time"}, to keep that double work small: <strong>{num(plan.both_sides)} table-weeks</strong>.</p>
        <div className="scroll"><table className="waves cards">
          <thead><tr><th>Reader</th><th className="time">{shortDate(terms.start)} to {date(latest(plan.total.off, terms.renewal))}</th><th>Days for the team</th><th>Moves with it</th><th>Filled twice meanwhile</th></tr></thead>
          <tbody>
            {plan.waves.map((w, i) => (
              <tr key={w.reader}><th scope="row">{i + 1}. {w.reader}</th>
                <td><div className="track"><span className="build" style={{ left: `${x(w.first)}%`, width: `${Math.max(1, x(w.last) - x(w.first))}%` }} />
                  <span className="renewal" style={{ left: `${x(terms.renewal)}%` }} /></div><small>{shortDate(w.first)} to {shortDate(w.last)}</small></td>
                <td data-label="Days for the team">{num(w.days)}</td><td data-label="Moves with it">{many(w.tables.length, "table")}, {many(w.jobs.length, "job or view", "jobs and views")}</td><td data-label="Filled twice meanwhile">{w.both ? many(w.both, "table") : "none"}</td></tr>))}
            <tr className="last"><th scope="row">Run both and compare</th>
              <td><div className="track"><span className="compare" style={{ left: `${x(plan.total.built)}%`, width: `${x(plan.total.off) - x(plan.total.built)}%` }} />
                <span className="renewal" style={{ left: `${x(terms.renewal)}%` }} /></div><small>off on {date(plan.total.off)}</small></td>
              <td className="none" /><td className="none" /><td className="none" /></tr>
          </tbody>
        </table></div>
        <p className="keys"><span className="k renewal" />license renews {date(terms.renewal)}</p>
      </section>
      <section>
        <h2>Does each of them still have to run?</h2>
        <p>Stop a reader and what only it needs stays behind too.</p>
        <ul className="readers">
          {plan.readers.map((r) => (
            <li key={r.who} className={r.stopped ? "off" : ""}>
              <strong>{r.who}</strong>
              <button aria-label={`${r.stopped ? "Keep" : "Stop"} ${r.who}`} disabled={busy || (!r.stopped && plan.readers.filter((o) => !o.stopped).length === 1)} onClick={() => stop(r.who, !r.stopped)}>{r.stopped ? "Keep it" : "Stop it"}</button>
              <span>{num(r.runs)} queries, last in {month(r.last)}{r.stopped ? ". Stopped." : r.in_window ? `. Rests on ${many(r.tables, "table")}.` : ". Not in the part of the log in use."}
                {plan.blind[r.who] && " Builds some SQL as it runs, so ask what else it reads."}</span></li>))}
        </ul>
        {idle.length > 0 && <p className="alarm">{idle.map((r) => r.who).join(", ")}: no query in the part of the log in use, so nothing is planned for it.</p>}
      </section>
    </>
  );
}
