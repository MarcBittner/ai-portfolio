import { explain, shortDate } from "../shared/explain.ts";
import { MOVE_DAYS } from "../shared/planner.ts";
import type { Advice } from "../shared/planner.ts";
import { addDays, daysBetween, isFrozen, outcome } from "../shared/rules.ts";
import type { Evidence, Settings } from "../shared/types.ts";

interface Props { evidence: Evidence; advice: Advice; settings: Settings; onOpen: (id: string) => void }

export function Board({ evidence, advice, settings, onOpen }: Props) {
  const days = MOVE_DAYS.map((d) => addDays(evidence.asOf, d));
  return (
    <section>
      <h2>Weddings by date</h2>
      <p className="small legend"><i className="mark" /> moves that morning <i className="ice" /> frozen, too close to the wedding <b className="off">61 → 63</b> headcount in Firebase, then in Postgres</p>
      <div className="scroll">
        <table className="board">
          <thead>
            <tr><th>Wedding</th><th>Date</th><th>Headcount</th>{days.map((d) => <th key={d} className="day">{shortDate(d).split(" ").slice(0, 2).join(" ").replace(",", "")}</th>)}<th>Why</th></tr>
          </thead>
          <tbody>
            {evidence.weddings.map((w) => {
              const reading = explain(w, evidence, advice, settings);
              const now = outcome(w, evidence.shipped);
              const onPostgres = w.store === "postgres";
              const left = daysBetween(evidence.asOf, w.date);
              return (
                <tr key={w.id} className={reading.tone}>
                  <th scope="row"><button className="link" onClick={() => onOpen(w.id)}>{w.couple}</button></th>
                  <td className="nowrap">{shortDate(w.date)} <span className="small">{left >= 0 ? `${left} d` : "over"}</span></td>
                  <td className="num nowrap">
                    {onPostgres ? w.headcount : now.headcount !== w.headcount ? <b className="off">{w.headcount} → {now.headcount}</b>
                      : now.differences.length ? <><b className="off">{w.headcount}</b> <span className="small">list differs</span></> : w.headcount}
                  </td>
                  {onPostgres ? <td colSpan={days.length} className="done">{w.split.length ? "two lists" : "on Postgres"}</td>
                    : MOVE_DAYS.map((d, i) => (
                      <td key={d} className={isFrozen(w, days[i]!, settings) ? "day ice" : "day"}>
                        {advice.plan.moves[w.id] === d && <i className="mark" title={`Moves on ${shortDate(days[i]!)}`} />}
                      </td>
                    ))}
                  <td className="why">{reading.text}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
