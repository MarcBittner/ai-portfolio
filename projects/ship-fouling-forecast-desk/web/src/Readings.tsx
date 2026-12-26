import { daysAtRest } from "./story";
import type { Judged } from "./types";
import { MONTHS } from "./types";

const WORD = { used: "Used", held: "Held back", dropped: "Not counted", confirms: "Confirms" };

export function Readings({ list }: { list: Judged[] }) {
  const inside = list.filter((r) => r.low <= r.slime && r.slime <= r.high).length;
  return (
    <section className="seen" aria-labelledby="readings-h">
      <h2 id="readings-h">Readings the forecast has seen</h2>
      <p className="hint">Each ship leaves one small patch untreated. "Forecast" is the 90% range just before the reading came in. {list.length > 0 && `${inside} of ${list.length} fell inside it.`}</p>
      {list.length === 0 ? <p>No reading yet. The forecast is only a first guess from temperature and food in the water.</p> : (
        <div className="wide tall">
          <table>
            <thead><tr><th>Ship and port</th><th>Slime</th><th>Forecast</th><th>What happened</th></tr></thead>
            <tbody>{[...list].reverse().map((r) => (
              <tr key={r.id} className={r.state}>
                <td><b>{r.ship}</b>, {r.port}<small>{MONTHS[r.month - 1].slice(0, 3)}, {daysAtRest(r.days)}, {r.source}</small></td>
                <td>{r.slime}%</td>
                <td>{r.low.toFixed(0)} to {r.high.toFixed(0)}%</td>
                <td><b>{WORD[r.state]}.</b> {r.why}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </section>
  );
}
