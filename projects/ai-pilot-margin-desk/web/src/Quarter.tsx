import { useEffect, useRef, useState } from "react";
import { counts, DECISIONS, usd } from "./logic";
import type { Desk, Review } from "./types";
import { Badge } from "./ui";

interface Props { desk: Desk; review: Review; waiting: boolean; commit: (d: Desk, what: string) => Promise<string | null> }

const NUMBERS = {
  build_weeks: "Build weeks", cash: "One-off cash, $", rollouts_per_team: "Rollouts per team",
  order_value: "Average order, $", product_cost_pct: "Product cost, % of order", payment_fee_pct: "Payment fee, %",
  shipping_cost: "Shipping and packing, $",
} as const;
type Key = keyof typeof NUMBERS;
const LIMIT_KEYS: Key[] = ["build_weeks", "cash", "rollouts_per_team"];
const COST_KEYS: Key[] = ["order_value", "product_cost_pct", "payment_fee_pct", "shipping_cost"];

const flat = (d: Desk) => ({ ...d.limits, ...d.economics }) as Record<string, string | number>;
const strings = (d: Desk) => Object.fromEntries(Object.entries(flat(d)).map(([k, v]) => [k, String(v)]));

function Panel({ desk, review, commit }: Omit<Props, "waiting">) {
  const [text, setText] = useState<Record<string, string>>(() => strings(desk));
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<number>();
  const waitingFor = useRef<(() => void) | null>(null);
  const typed = useRef(false);
  useEffect(() => { if (!typed.current) { setText(strings(desk)); setError(null); } }, [desk]);
  useEffect(() => () => waitingFor.current?.(), []); // leaving the page at once still counts what was typed

  function change(key: string, value: string) {
    const next = { ...text, [key]: value };
    setText(next);
    typed.current = true;
    window.clearTimeout(timer.current);
    const run = async () => {
      window.clearTimeout(timer.current);
      waitingFor.current = null;
      const got: Record<string, number> = {};
      for (const [k, name] of Object.entries(NUMBERS)) {
        const v = next[k].replace(/[,$%\s]/g, "");
        if (!v || !Number.isFinite(Number(v))) { typed.current = false; return setError(`${name}: enter a number.`); }
        got[k] = Number(v);
      }
      const pick = (keys: Key[]) => Object.fromEntries(keys.map((k) => [k, got[k]]));
      const name = key === "sureness" ? "How sure" : NUMBERS[key as Key].replace(/, .*/, "");
      const was = flat(desk)[key];
      const shown = key === "sureness" ? "" : ` from ${was.toLocaleString("en-US")} to ${got[key].toLocaleString("en-US")}`;
      const problem = await commit({
        ...desk, limits: { ...pick(LIMIT_KEYS), sureness: next.sureness } as Desk["limits"],
        economics: pick(COST_KEYS) as unknown as Desk["economics"],
      }, `${name} changed${shown}`);
      typed.current = false;
      setError(problem);
    };
    waitingFor.current = run;
    timer.current = window.setTimeout(run, 500);
  }
  const input = (k: Key) => (
    <label key={k}><span>{NUMBERS[k]}</span>
      <input inputMode="decimal" value={text[k]} maxLength={14} onChange={(e) => change(k, e.target.value)} /></label>
  );
  const meter = (used: number, of: number, label: string) => (
    <div className="meter"><span>{label}</span><div><i style={{ width: `${of ? Math.min(100, (used / of) * 100) : 0}%` }} /></div></div>
  );
  return (
    <aside className="card panel">
      <h2>This quarter's limits</h2>
      {LIMIT_KEYS.map(input)}
      <label><span>Count each result at</span>
        <select value={text.sureness} onChange={(e) => change("sureness", e.target.value)}>
          <option value="95">its low end, 95% sure</option>
          <option value="80">its low end, 80% sure</option>
          <option value="middle">its middle, no caution</option>
        </select></label>
      {meter(review.used_weeks, desk.limits.build_weeks, `${review.used_weeks} of ${desk.limits.build_weeks} build weeks used`)}
      {meter(review.used_cash, desk.limits.cash, `${usd(review.used_cash)} of ${usd(desk.limits.cash)} cash used`)}
      <h2>What an order leaves</h2>
      {COST_KEYS.map(input)}
      <p>Margin per order: <b>${review.order_margin.toFixed(2)}</b></p>
      {error && <p className="error" role="alert">{error} The plan still uses the last good numbers.</p>}
    </aside>
  );
}

export function Quarter({ desk, review, waiting, commit }: Props) {
  const byId = Object.fromEntries(desk.pilots.map((p) => [p.id, p]));
  const biggest = [...desk.pilots].sort((a, b) => b.claim - a.claim)[0];
  const n = desk.pilots.length;
  return (
    <>
      <p className="who">For the person who owns AI at a consumer brand</p>
      <h1>{n} AI {n === 1 ? "pilot claims" : "pilots claim"} {usd(review.claimed_total)} a year. {usd(review.stands_total)} stands up.</h1>
      <p className="lead">Each claim is recounted as margin that would not have come without the tool. Then the desk picks what to scale
        with this quarter's build weeks, cash and teams.</p>
      {biggest && <ol className="steps">
        <li><a href={`#/pilot/${biggest.id}`}>Open the biggest claim</a><span>See where {usd(biggest.claim)} goes.</span></li>
        <li><a href="#/claim">{waiting ? "Read the new claim" : "Read a claim"}</a><span>{waiting ? "One team wants a rollout now." : "Paste an owner's note."}</span></li>
        <li><a href="#limits" onClick={(e) => { e.preventDefault(); document.getElementById("limits")?.scrollIntoView({ behavior: "smooth" }); }}>Change a limit</a>
          <span>Try One-off cash at 70,000.</span></li>
        <li><a href="#/memo">Open the memo</a><span>The decisions, ready to send.</span></li>
      </ol>}
      <div className="columns">
        <section className="plan">
          <p className="total">The plan takes <b>{usd(review.plan_total)}</b> in the first 12 months, after costs.</p>
          {n === 0 && <p className="card">No pilots yet. Press Reset sample data, read a claim, or load your own table.</p>}
          {DECISIONS.map(([d, title, sub]) => {
            const rows = review.pilots.filter((p) => p.decision === d && byId[p.id]);
            return rows.length === 0 ? null : (
              <section key={d} className="group">
                <h2><Badge decision={d} /> <small>{sub}</small></h2>
                <div className="scroll"><table className="pilots">
                  <thead><tr><th>Pilot</th><th className="r">Claims</th><th className="r">Stands up</th><th>Why, and what is next</th></tr></thead>
                  <tbody>{rows.map((r) => {
                    const p = byId[r.id];
                    return (
                      <tr key={r.id}>
                        <td><a href={`#/pilot/${r.id}`} aria-label={`${title}: ${p.name}`}>{p.name}</a><small>{p.team}</small></td>
                        <td className="r" data-l="Claims">{usd(p.claim)}</td>
                        <td className="r" data-l="Stands up"><b>{usd(counts(r))}</b></td>
                        <td>{r.why} <span className="todo">{r.next_step}</span></td>
                      </tr>
                    );
                  })}</tbody>
                </table></div>
              </section>
            );
          })}
        </section>
        <div id="limits"><Panel desk={desk} review={review} commit={commit} /></div>
      </div>
    </>
  );
}
