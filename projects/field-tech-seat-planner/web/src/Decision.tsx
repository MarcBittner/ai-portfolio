import { useEffect, useRef, useState } from "react";
import { getStress } from "./api";
import { CoverMap } from "./CoverMap";
import { NumberField } from "./NumberField";
import type { Option, Plan, Rules, Scenario, Stress } from "./types";
import { costLines, one, ranked, seatName, shortlist, sturdiest, usd } from "./view";

type Field = { rule: keyof Rules; label: string; unit: string; min: number; max: number; step?: number; whole?: boolean };

const MAIN: Field[] = [
  { rule: "desk_spare", label: "Help desk spare hours", unit: "h a week", min: 0, max: 2000 },
  { rule: "walkups_to_desk", label: "Walk-ups technicians send to the help desk", unit: "%", min: 0, max: 100, step: 5 },
  { rule: "stopped_days", label: "Work stopped: hands on site within", unit: "business days", min: 1, max: 5, whole: true },
  { rule: "partner_days", label: "Partner arrives within", unit: "business days", min: 1, max: 10, whole: true },
  { rule: "max_drive", label: "Longest drive, one way", unit: "hours", min: 0, max: 8, step: 0.5 },
  { rule: "growth", label: "Expected change in tickets", unit: "%", min: -90, max: 300, step: 5 },
];
const MONEY: Field[] = [
  { rule: "seat_cost", label: "One technician seat", unit: "$ a year", min: 0, max: 1_000_000, step: 1000 },
  { rule: "callout", label: "Partner call-out, first hour included", unit: "$", min: 0, max: 10_000 },
  { rule: "partner_hour", label: "Partner, each further hour", unit: "$", min: 0, max: 5_000 },
  { rule: "mile_cost", label: "Driving", unit: "$ a mile", min: 0, max: 20, step: 0.05 },
  { rule: "lost_day", label: "One person unable to work", unit: "$ a day", min: 0, max: 20_000, step: 10 },
  { rule: "desk_hour", label: "Help desk time", unit: "$ an hour", min: 0, max: 1_000 },
  { rule: "ship_cost", label: "Shipping a part or laptop", unit: "$", min: 0, max: 5_000 },
  { rule: "min_saving", label: "Only change the seat for at least", unit: "$ a year", min: 0, max: 1_000_000, step: 1000 },
  { rule: "routine_days", label: "Other tickets: hands on site within", unit: "business days", min: 1, max: 20, whole: true },
  { rule: "load", label: "Plan technicians up to", unit: "% of field hours", min: 10, max: 100, step: 5 },
  { rule: "gap_weeks", label: "Weeks until a hire starts", unit: "weeks", min: 0, max: 52, whole: true },
];

type Props = {
  scenario: Scenario;
  plan: Plan;
  shown: Option;
  show: (city: string | null) => void;
  setRule: (key: keyof Rules, value: number) => void;
};

export function Decision({ scenario, plan, shown, show, setRule }: Props) {
  const { advice, options } = plan;
  const [all, setAll] = useState(false);
  const reference = options.find((o) => o.city === advice.reference)!;
  const vacated = scenario.team.find((t) => t.seat === scenario.leaver)?.home ?? null;
  const fields = (list: Field[]) =>
    list.map(({ rule, ...f }) => <NumberField key={rule} {...f} value={scenario.rules[rule]} onValue={(v) => setRule(rule, v)} />);
  return (
    <>
      <div className="split">
        <section>
          <h2>{shown.city ? `Cover with the seat in ${shown.city}` : "Cover with no seat"}</h2>
          <CoverMap offices={scenario.offices} needs={plan.needs} option={shown} vacated={vacated} />
        </section>
        <section className="levers">
          <h2>Your standards and limits</h2>
          <p className="live"><b>{advice.title}.</b>{advice.blocked && ` Refused: ${advice.blocked.city ? `a seat in ${advice.blocked.city}` : "having no seat"}, ${advice.blocked.why}.`}</p>
          {fields(MAIN)}
          <details>
            <summary>Costs and planning rules</summary>
            {fields(MONEY)}
          </details>
        </section>
      </div>

      <section>
        <div className="bar">
          <h2>Where the seat could go</h2>
          <button className="quiet" onClick={() => setAll(!all)}>{all ? "Show the short list" : `Show all ${options.length} options`}</button>
        </div>
        <div className="scroll">
          <table className="cards">
            <thead>
              <tr>
                <th>Seat in</th><th>Check</th><th className="n">Yearly cost</th><th className="n">Against {advice.reference ? `refilling in ${advice.reference}` : "no new seat"}</th>
                <th className="n">Partner bill</th><th className="n">Late work-stopped tickets, a quarter</th><th className="n">Help desk takes on</th>
              </tr>
            </thead>
            <tbody>
              {(all ? ranked(options) : shortlist(options, advice)).map((o) => (
                <tr key={seatName(o.city)} className={o.city === shown.city ? "on" : ""}>
                  <td><button className="link" aria-pressed={o.city === shown.city} onClick={() => show(o.city)}>{seatName(o.city)}</button></td>
                  <td data-label="Check">{o.fails.length ? <span className="bad">Refused: {o.fails.join("; ")}</span> : o.city === advice.city ? <b>Advised</b> : "Passes"}</td>
                  <td className="n" data-label="Yearly cost">{usd(o.yearly)}</td>
                  <td className="n" data-label={advice.reference ? `Against refilling in ${advice.reference}` : "Against no new seat"}>{o === reference ? "-" : `${o.yearly > reference.yearly ? "+" : ""}${usd(o.yearly - reference.yearly)}`}</td>
                  <td className="n" data-label="Partner bill">{usd(o.cost.partner)}</td>
                  <td className="n" data-label="Late work-stopped tickets, a quarter">{Math.round(o.late_quarter)}</td>
                  <td className="n" data-label="Help desk takes on">{one(o.desk)} h a week</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <CostSplit shown={shown} reference={reference} />

      <StressTest scenario={scenario} plan={plan} />

      <section>
        <h2>Technician load, {shown.city ? `seat in ${shown.city}` : "no seat"}</h2>
        <div className="scroll">
          <table className="cards">
            <thead><tr><th>City</th><th className="n">Seats</th><th>Load against the planned limit</th><th>Drives to</th></tr></thead>
            <tbody>
              {shown.hubs.map((h) => (
                <tr key={h.city}>
                  <td>{h.city}</td>
                  <td className="n" data-label="Seats">{h.seats}</td>
                  <td data-label="Load">
                    <div className="load">
                      <span className="meter"><span className={h.used > h.cap + 1e-6 ? "over" : ""} style={{ width: `${Math.min(100, h.cap ? (h.used / h.cap) * 100 : 100)}%` }} /></span>
                      {one(h.used)} of {one(h.cap)} h
                    </div>
                  </td>
                  <td data-label="Drives to">{shown.offices.filter((o) => o.how === "drive" && o.from === h.city).map((o) => o.office).join(", ") || "Own office only"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function CostSplit({ shown, reference }: { shown: Option; reference: Option }) {
  const before = costLines(reference), same = shown === reference;
  const signed = (x: number) => `${Math.round(x) > 0 ? "+" : ""}${usd(x)}`;
  const name = (o: Option) => (o.city ? `Seat in ${o.city}` : "No seat");
  return (
    <section>
      <h2>What the yearly cost is made of</h2>
      <p className="soft">Paid out is money that leaves the budget. Working time is hours and lost days at the prices you set.</p>
      <table className="split-cost">
        <thead><tr><th /><th className="n">{name(shown)}</th>{!same && <><th className="n">{name(reference)}</th><th className="n">Change</th></>}</tr></thead>
        <tbody>
          {[...costLines(shown), { name: "Yearly cost", value: shown.yearly, sum: true }].map((l, i) => {
            const old = before[i]?.value ?? reference.yearly;
            return (
              <tr key={l.name} className={l.sum ? "sum" : ""}>
                <td>{l.name}</td><td className="n">{usd(l.value)}</td>
                {!same && <><td className="n">{usd(old)}</td><td className="n">{signed(l.value - old)}</td></>}
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}

function StressTest({ scenario, plan }: { scenario: Scenario; plan: Plan }) {
  const [state, setState] = useState<{ result?: Stress; error?: string; busy?: boolean }>({});
  const running = useRef<AbortController | null>(null);
  useEffect(() => {
    setState({});
    return () => running.current?.abort();
  }, [scenario]);

  async function run() {
    const c = (running.current = new AbortController());
    setState({ busy: true });
    try {
      const result = await getStress(scenario, c.signal);
      if (!c.signal.aborted) setState({ result });
    } catch (e) {
      if (!c.signal.aborted) setState({ error: (e as Error).message });
    }
  }

  const { result, error, busy } = state;
  return (
    <section>
      <div className="bar">
        <h2>What would change this advice?</h2>
        <button id="test-advice" onClick={run} disabled={busy}>{busy ? "Testing…" : "Test this advice"}</button>
      </div>
      {!result && !error && <p className="soft">Changes seven assumptions, one at a time, and prices every city again.</p>}
      {error && <p className="bad" role="alert">{error}</p>}
      {result && (
        <>
          <p>
            <b>{sturdiest(result, plan.options, plan.advice)}</b> Holds means: passes the checks and stays within your threshold of the cheapest.
          </p>
          <p className="swipe">Swipe the table sideways for more columns.</p>
          <div className="scroll">
            <table className="wide">
              <thead><tr><th>If</th>{result.contenders.map((c) => <th key={seatName(c)}>{seatName(c)}</th>)}<th>The advice becomes</th></tr></thead>
              <tbody>
                {result.cases.map((c) => (
                  <tr key={c.case}>
                    <td>{c.case}</td>
                    {c.results.map((r, i) => (
                      <td key={i} className={r.holds ? "good" : "soft"}>{r.holds ? "Holds" : r.fails ? "Refused" : `${usd(r.gap ?? 0)} dearer`}</td>
                    ))}
                    <td>{c.title}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
