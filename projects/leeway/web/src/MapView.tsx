import { useState } from "react";
import { counts, num, type MapData, pct, shortName, VERDICT, worth } from "./model";
import { Badge, FloorChart, Stat } from "./parts";

export default function MapView({ map, open, tour }: { map: MapData; open: (t: string) => void; tour: () => void }) {
  const [minutes, setMinutes] = useState(12);
  const [cost, setCost] = useState(18);
  const c = counts(map.types);
  const shown = map.types.filter((r) => r.later_cases >= 30);
  const money = worth(map.types, minutes, cost);
  const best = map.types.find((r) => r.type === "Pharmacy / Weight Control") ?? shown[0];
  const green = shown.filter((r) => r.verdict === "run_alone");
  const needy = shown.filter((r) => r.verdict !== "run_alone" && r.more_cases).sort((a, b) => a.more_cases! - b.more_cases!).slice(0, 5);
  return (
    <>
      <section className="hero">
        <h1>How much of this work may an AI decide alone?</h1>
        <p className="lead">
          Leeway reads past expert decisions and tests, per kind of case, whether a simple rule would have been right often enough on later cases. It only ever approves. It never denies.
        </p>
        <div className="verdicts" data-tour="answer">
          {(["run_alone", "suggest", "do_not", "no_data"] as const).map((v) => (
            <div key={v} className={`count ${v}`}>
              <strong>{c[v]}</strong>
              <span>{VERDICT[v].word.toLowerCase()}</span>
            </div>
          ))}
        </div>
        <p className="muted">
          Of {c.shown} kinds of case with at least 30 later cases. Another {num(map.types_total - c.shown)} rarer kinds have too few to judge. {green.length === 0 ? "Nothing here has earned it yet; see what would be needed below." : `Green: ${green.map((g) => shortName(g.type)).join(", ")}.`}
        </p>
        <div className="actions">
          <button className="primary" onClick={() => best && open(best.type)}>
            Open the best example
          </button>
          <button onClick={tour}>3-minute tour</button>
        </div>
      </section>

      <section className="panel">
        <h2>What it is worth on your numbers</h2>
        <div className="money">
          <label>
            Minutes a person spends per case
            <input type="number" min={0} max={600} value={minutes} onChange={(e) => setMinutes(Math.max(0, Number(e.target.value)))} />
          </label>
          <label>
            Cost of that review per case, in dollars
            <input type="number" min={0} max={10000} value={cost} onChange={(e) => setCost(Math.max(0, Number(e.target.value)))} />
          </label>
          <Stat label="Cases that may skip review" value={num(money.alone)} note={`of ${num(map.later_cases)} later cases (${pct(money.alone / map.later_cases, 1)})`} />
          <Stat label="Hours and dollars not spent" value={`${num(money.hours)} h · $${num(money.cost)}`} note="your assumption, times the count" />
          <Stat label="Wrong approvals to budget for" value={money.alone ? `up to ${Math.ceil(money.errorsBound)}` : "0"} note="from the floor, not from the average" />
        </div>
      </section>

      <section className="panel">
        <h2>Every kind with enough later cases</h2>
        <p>
          The dot is the floor: how often the rule is right in the worst case the later data still allows (95 % Wilson interval). A kind is green only if the dot passes {pct(map.target)} and also beats approving everything.
        </p>
        <FloorChart rows={shown.filter((r) => r.verdict !== "no_data")} target={map.target} strict={map.strict} onPick={open} />
      </section>

      <section className="panel">
        <h2>The table</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Kind of case</th>
                <th>Verdict</th>
                <th className="r">Later cases</th>
                <th className="r">With facts</th>
                <th className="r">Rule approved</th>
                <th className="r">Wrong</th>
                <th className="r">Floor</th>
                <th>Why</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((r) => (
                <tr key={r.type}>
                  <td>
                    <button className="link" onClick={() => open(r.type)}>
                      {r.type}
                    </button>
                  </td>
                  <td>
                    <Badge v={r.verdict} />
                  </td>
                  <td className="r">{num(r.later_cases)}</td>
                  <td className="r">{num(r.later_with_facts)}</td>
                  <td className="r">{num(r.covered)}</td>
                  <td className="r">{r.errors}</td>
                  <td className="r">{r.covered ? r.floor.toFixed(3) : "n/a"}</td>
                  <td className="why">{r.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {needy.length > 0 && (
        <section className="panel">
          <h2>Closest to earning it</h2>
          <ul>
            {needy.map((r) => (
              <li key={r.type}>
                <button className="link" onClick={() => open(r.type)}>
                  {r.type}
                </button>
                : about {num(r.more_cases!)} more {r.verdict === "no_data" ? "later cases with facts" : "covered later cases at the same error rate"}.
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="panel source">
        <h2>Where this comes from</h2>
        <p>
          <a href={map.page}>{map.name}</a>, {map.publisher}. {map.about}
        </p>
        <p className="muted">
          {num(map.ingest.rows_read)} rows read; {num(map.earlier_cases)} used to find rules{map.split.train_years ? ` (review years ${map.split.train_years[0]} to ${map.split.train_years.at(-1)})` : ""}, {num(map.later_cases)} held back to test them
          {map.split.test_years ? ` (${map.split.test_years.join(" and ")})` : ""}. {num(map.later_without_facts)} of the later cases record no usable facts and go to a person unless a whole kind is approved. Built {map.built}.
        </p>
      </section>
    </>
  );
}
