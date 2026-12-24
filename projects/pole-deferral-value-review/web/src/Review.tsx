import { useEffect, useRef, useState } from "react";
import type { Shared } from "./App";
import { download, send } from "./api";
import type { Assumptions, Late, Quarter, ValueName } from "./types";
import { useLoad } from "./useLoad";
import { count, many, money, percent, signed } from "./view";

const STEPS: [ValueName, string, string][] = [
  ["agreed", "Agreed", "What the contract promised, at the average planned cost"],
  ["proven", "Proven", "In the plan, and the check says keep on measured strength"],
  ["used", "Used", "Proven, and the work order was really cancelled or moved after the result"],
  ["booked", "Booked", "Used, and the finance period is closed"],
];

function LateExport({ summary, act }: Shared) {
  const [late, setLate] = useState<Late>();
  const say = (r: Late) => `${r.file}: ${many(r.changed.length, "order")} changed. Used value moved by ${signed(r.value_change)}.`;
  const load = async (body?: unknown) => { const r = await act(() => send<Late>("/api/orders/late", body), say); if (r) setLate(r); };
  return (
    <>
      <h3>A later export of work orders</h3>
      <p>Orders that were stopped can come back. A later export changes this quarter. It never rewrites a signed one.</p>
      {summary.sample
        ? <button className="second" onClick={() => load()}>Load the late export</button>
        : <label>Later work order export <input type="file" accept=".csv,text/csv" onChange={async (e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) await load({ name: f.name, text: await f.text() }); }} /></label>}
      {late && (late.changed.length === 0 ? <p>Nothing in it is different from the last export.</p> : <div className="scroll tall"><table>
        <thead><tr><th>Pole</th><th>Order</th><th>Planner</th><th>Was</th><th>Now</th><th>Changed</th><th className="n">Used value</th><th>Was booked</th><th>Last signed in</th></tr></thead>
        <tbody>{late.changed.map((r) => <tr key={r.order_id}><td>{r.pole_id}</td><td>{r.order_id}</td><td>{r.planner}</td><td>{r.was}</td><td>{r.now}</td><td>{r.changed_date ?? ""}</td><td className="n">{signed(r.value_change)}</td><td>{r.was_booked ? "yes" : "no"}</td><td>{r.signed_in ?? "not signed"}</td></tr>)}</tbody>
      </table></div>)}
    </>
  );
}

export function Review(shared: Shared) {
  const { summary, version, act, go } = shared;
  const [quarters, error] = useLoad<Quarter[]>("/api/quarters", version);
  const [assumptions] = useLoad<Assumptions>("/api/assumptions", version);
  const [skipped] = useLoad<string[]>("/api/not-counted", 0);
  const [rate, setRate] = useState<string>();
  const table = useRef<HTMLDivElement>(null), shown = !!quarters && !!assumptions;
  useEffect(() => { if (table.current) table.current.scrollLeft = table.current.scrollWidth; }, [shown]);
  if (!quarters || !assumptions) return error ? <p role="alert">{error}</p> : <p className="quiet">Loading…</p>;
  const a = assumptions.values, shownRate = rate ?? String(+(Number(a.discount_rate) * 100).toFixed(4));
  const c = summary.contract, valid = shownRate.trim() !== "" && Number(shownRate) >= 0 && Number(shownRate) <= 50;
  const gap = summary.values.proven.value - summary.values.used.value;
  return (
    <>
      <h2>Value review {summary.quarter}</h2>
      <p className="finding">{money(gap)} is proven but not used: {many(summary.values.proven.poles - summary.values.used.poles, "pole")} where the check says keep and no counted order change followed.</p>
      <div className="scroll" ref={table}>
        <table className="quarters">
          <thead><tr><th>Running total</th>{quarters.map((q) => <th key={q.quarter} className="n">{q.quarter}<small>signed {q.signed_on}<br />at {percent(q.discount_rate)}</small></th>)}<th className="n now">{summary.quarter}<small>open, as of {summary.review_date}<br />at {percent(Number(a.discount_rate))}</small></th></tr></thead>
          <tbody>
            {STEPS.map(([key, label, how]) => {
              const now = summary.values[key];
              return (
                <tr key={key}><th scope="row">{label}<small>{how}</small></th>
                  {quarters.map((q) => (
                    <td key={q.quarter} className="n">{money(q.signed[key].value)}<small>{many(q.signed[key].poles, "pole")}</small>
                      {q.restated[key].value !== 0 && <small className="restated">restated by {signed(q.restated[key].value)}</small>}</td>))}
                  <td className="n now">{now ? <>{money(now.value)}<small>{many(now.poles, "pole")}</small></> : <button className="link" onClick={() => go("assumptions")}>Enter the target</button>}</td>
                </tr>
              );
            })}
            {quarters.some((q) => q.reasons.length > 0) && <tr><th scope="row">Why restated</th>{quarters.map((q) => <td key={q.quarter} className="reason">{q.reasons.join("; ")}</td>)}<td className="now" /></tr>}
          </tbody>
        </table>
      </div>
      <ul className="narrow small">{STEPS.map(([key, label, how]) => <li key={key}><b>{label}:</b> {how}.</li>)}</ul>
      <div className="row">
        <form className="row" onSubmit={async (e) => {
          e.preventDefault();
          if (valid && await act(() => send("/api/assumptions", { discount_rate: Number(shownRate) / 100 }, "PUT"), () => `Discount rate is now ${shownRate} %. Signed quarters keep their numbers.`)) setRate(undefined);
        }}>
          <label>Discount rate <input inputMode="decimal" size={5} value={shownRate} onChange={(e) => setRate(e.target.value)} /> %</label>
          <button className="second" disabled={!valid}>Change the discount rate</button>
          {!valid && <span className="bad small" role="alert">Enter a rate from 0 to 50.</span>}
        </form>
        <button onClick={() => act(() => download("/api/review.xlsx", "value-review.xlsx"), () => "Downloaded value-review.xlsx.")}>Download the review workbook</button>
      </div>
      <p className="quiet small">Value of deferring = cost x (1 - ((1 + cost growth) / (1 + discount rate)) ^ years). Now {percent(Number(a.cost_growth))} growth and {String(a.deferral_years)} years. These are assumptions. <button className="link" onClick={() => go("assumptions")}>Change them</button></p>

      <h3>Beside the four values</h3>
      <div className="scroll"><table>
        <tbody>
          <tr><th scope="row">Cost moved out of the plan</th><td className="n">{money(summary.values.used.dollars)}</td><td className="wide">Planned cost of the used poles. It is paid later, so it is not a saving.</td></tr>
          <tr><th scope="row">Spent anyway</th><td className="n">{money(summary.spent_anyway.dollars)}</td><td className="wide"><button className="link" onClick={() => go("spent_anyway")}>{many(summary.spent_anyway.poles, "pole")}</button> replaced after the result said keep.</td></tr>
          <tr><th scope="row">Reinforced instead</th><td className="n">{money(summary.reinforced.value - summary.reinforced.cost)}</td><td className="wide">{many(summary.reinforced.poles, "weak pole")}: {money(summary.reinforced.value)} from deferring, less {money(summary.reinforced.cost)} for the reinforcement.</td></tr>
          <tr><th scope="row">Changed before the result</th><td className="n">{money(summary.before_result.dollars)}</td><td className="wide">{many(summary.before_result.poles, "proven pole")} whose order changed before the check was known. Not counted.</td></tr>
          <tr><th scope="row">No order found</th><td className="n">{money(summary.no_order.dollars)}</td><td className="wide">{many(summary.no_order.poles, "proven pole")} without a matched order. Not counted as used.</td></tr>
        </tbody>
      </table></div>

      <h3>The contract</h3>
      <ul>
        {summary.values.agreed && <li>Defer {count(summary.values.agreed.poles)} replacements{c.target_date && ` by ${c.target_date}`}: {count(summary.values.proven.poles)} proven, {count(summary.values.used.poles)} used.</li>}
        <li>All planned poles checked: {count(c.planned_checked)} of {count(c.planned_rows)}.{c.planned_checked < c.planned_rows && " The rest are not in the pole list."}</li>
        <li>Results within {c.results_days} days: {count(c.on_time)} of {count(c.dated)}.</li>
      </ul>
      <LateExport {...shared} />
      <h3>What is not counted</h3>
      <ul>{skipped?.map((s) => <li key={s}>{s}</li>)}</ul>
    </>
  );
}
