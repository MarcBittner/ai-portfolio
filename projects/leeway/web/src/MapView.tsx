import { useState } from "react";
import { bar, counts, headline, label, lower, nearest, num, type MapData, pct, untested, VERDICT, worth } from "./model";
import { Badge, FloorChart, Stat } from "./parts";

const clamp = (v: string, max: number) => Math.min(max, Math.max(0, Number(v) || 0));

export default function MapView({ map, open, tour }: { map: MapData; open: (t: string) => void; tour: () => void }) {
  const [minutes, setMinutes] = useState(12);
  const [rate, setRate] = useState(90);
  const c = counts(map.types);
  const shown = map.types.filter((r) => r.later_cases >= 30);
  const money = worth(map.types, minutes, rate);
  const close = nearest(shown, map.target);
  const near = close[0];
  const thin = untested(shown).slice(0, 6);
  const best = near ?? shown[0];
  const noAi = money.from.filter((r) => r.verdict === "no_ai");
  const perCase = (minutes / 60) * rate;
  return (
    <>
      <section className="hero">
        <h1>How much of this work may an AI decide alone?</h1>
        <p className="lead">Give it a client’s past decisions. It says which cases an AI may approve alone, which need a person, and what proof is missing. It never denies.</p>
        <div data-tour="answer">
          <p className="headline">{headline(map.types, map.target)}</p>
          <div className="verdicts">
            {(["run_alone", "no_ai", "suggest", "do_not", "no_data"] as const).map((v) => (
              <div key={v} className={`count ${v}`}>
                <strong>{c[v]}</strong>
                <span>{v === "run_alone" ? "an AI rule earned it: may run alone" : lower(VERDICT[v].word)}</span>
              </div>
            ))}
          </div>
          {near && (
            <p>
              <strong>What it would take.</strong> A rule must show a floor above {pct(map.target)} and above what approving everything already gets.{" "}
              {near.more_cases ? (
                <>
                  For {lower(label(near))} the floor is {pct(near.floor, 1)} and the bar is {pct(bar(near, map.target), 1)}: about {num(near.more_cases)} more reviewed cases at the same error rate.
                </>
              ) : null}{" "}
              “Not yet, and this is what is missing” is the useful answer.
            </p>
          )}
        </div>
        <p className="muted">
          Of {c.shown} kinds of case with at least 30 later cases. Another {num(map.types_total - c.shown)} rarer kinds have too few to judge.
        </p>
        <div className="actions">
          <button className="primary" onClick={() => best && open(best.type)}>
            {near ? "Open the nearest kind" : "Open the first kind"}
          </button>
          <button onClick={tour}>3-minute tour</button>
        </div>
      </section>

      <section className="panel">
        <h2>What it is worth on your numbers</h2>
        <div className="money">
          <label>
            Minutes a person spends per case
            <input type="number" min={0} max={240} value={minutes} onChange={(e) => setMinutes(clamp(e.target.value, 240))} />
          </label>
          <label>
            What that person costs per hour, in dollars
            <input type="number" min={0} max={1000} value={rate} onChange={(e) => setRate(clamp(e.target.value, 1000))} />
          </label>
          <Stat label="Cases that may skip review" value={num(money.alone)} note={`of ${num(map.later_cases)} later cases (${pct(money.alone / map.later_cases, 1)})`} />
          <Stat label="Hours and dollars not spent" value={`${num(money.hours)} h · $${num(money.cost)}`} note="your assumption, times the count" />
          <Stat label="Wrong approvals to budget for" value={money.alone ? `up to ${Math.ceil(money.errorsBound)}` : "0"} note="from the floor, not from the average" />
        </div>
        <p>
          {money.noAi > 0 && (
            <>
              {num(money.noAi)} of these come from {noAi.map((r) => lower(label(r))).join(" and ")}, {noAi.length === 1 ? "the kind that needs no AI" : "kinds that need no AI"}.{" "}
            </>
          )}
          {num(money.earned)} come from kinds where an AI earned it.
        </p>
      </section>

      <section className="panel">
        <h2>Every kind with enough later cases</h2>
        <p>
          The dot is the floor: the worst accuracy the later cases still allow (95 % Wilson interval). Green would mean an AI rule earned it: the dot passes {pct(map.target)} and sits right of the mark for approving everything.
          {c.no_ai > 0 && " A blue ring is a kind where approving every case already passes, so no AI is needed."}
        </p>
        <FloorChart rows={shown.filter((r) => r.verdict !== "no_data")} target={map.target} strict={map.strict} onPick={open} />
      </section>

      {close.length > 0 && (
        <section className="panel">
          <h2>Closest to earning it</h2>
          <p>Rules that already cover later cases and were right more than 90 % of the time. Smallest gap to the bar first.</p>
          <ul>
            {close.map((r) => (
              <li key={r.type}>
                <button className="link" onClick={() => open(r.type)}>
                  {label(r)}
                </button>
                : {num(r.right)} of {num(r.covered)} right, floor {pct(r.floor, 1)} against a bar of {pct(bar(r, map.target), 1)}.
                {r.more_cases !== null && r.more_cases > 0 && r.more_cases <= 1000 && ` Cost of proof: about ${num(r.more_cases)} more reviewed cases, $${num(r.more_cases * perCase)} of review at your numbers.`}
              </li>
            ))}
          </ul>
        </section>
      )}

      {thin.length > 0 && (
        <section className="panel">
          <h2>Too few cases to test</h2>
          <ul>
            {thin.map((r) => (
              <li key={r.type}>
                <button className="link" onClick={() => open(r.type)}>
                  {label(r)}
                </button>
                : {num(r.more_cases!)} more {r.why.includes("earlier cases") ? "earlier" : "later"} cases with facts before it can be tested at all.
              </li>
            ))}
          </ul>
        </section>
      )}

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
                <th className="r">Approved</th>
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
                      {label(r)}
                    </button>
                    {r.label && r.label !== r.type && <div className="sub">{r.type}</div>}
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

      <section className="panel source">
        <h2>Where this comes from</h2>
        <p>
          <a href={map.page}>{map.name}</a>, {map.publisher}. {map.about}
        </p>
        <p className="muted">
          {num(map.ingest.rows_read)} rows read; {num(map.earlier_cases)} used to find rules{map.split.train_years ? ` (review years ${map.split.train_years[0]} to ${map.split.train_years.at(-1)})` : ""}, {num(map.later_cases)} held back to test them
          {map.split.test_years ? ` (${map.split.test_years.join(" and ")})` : ""}. {num(map.later_without_facts)} of the later cases have under 200 characters of facts left once every sentence that judges is removed. Such a case goes to a person unless its whole kind is approved. Built {map.built}.
        </p>
      </section>
    </>
  );
}
