import { useEffect, useState } from "react";
import { exact, fromForm, pct, toForm, usd, waterfall, withoutPilot, withPilot, type Form } from "./logic";
import { PilotForm } from "./PilotForm";
import type { Desk, Pilot, Review, Row } from "./types";
import { Badge } from "./ui";

const pts = (x: number) => `${x > 0 ? "+" : ""}${(x * 100).toFixed(Math.abs(x) < 0.001 ? 3 : 1)}`;

function Bridge({ pilot, row }: { pilot: Pilot; row: Row }) {
  const shown = row.bridge.filter((s) => Math.abs(s.amount) >= 0.5);
  const counted = row.net_low !== null;
  const bars = waterfall(pilot.claim, shown);
  return (
    <section className="card">
      <h2>From the claim to the money</h2>
      <p className="muted">{pilot.claim_basis ? `How the team got to its claim: “${pilot.claim_basis}”.` : "The team gave no basis for its claim."}</p>
      <div className="scroll">
        <table className="bridge">
          <thead><tr><th>Step</th><th aria-label="Bar" /><th className="r">Dollars</th></tr></thead>
          <tbody>
            {bars.map((b, i) => (
              <tr key={i} className={b.kind} title={`${b.label}: ${exact(b.amount)}`}>
                <td>{b.kind === "end" && !counted ? "Counted for now" : b.label}</td>
                <td className="plot"><i className={b.kind === "step" && b.amount > 0 ? "up" : b.kind}
                  style={{ left: `${b.left}%`, width: `max(2px, ${b.width}%)` }} /></td>
                <td className="r">{b.kind === "step" && b.amount > 0 ? "+" : ""}{exact(b.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {counted && pilot.value_kind === "orders" && pilot.orders_per_success && <p className="muted">Counts each success of the first 12 months
        with its {pilot.orders_per_success} orders over the 12 months after it, so part of the money comes later.</p>}
      {row.removed_units >= 1 && <p className="muted">Another pilot in the plan keeps {Math.round(row.removed_units).toLocaleString("en-US")} of
        the {pilot.annual_units.toLocaleString("en-US")} {pilot.unit_name} from getting this far.</p>}
    </section>
  );
}

function Range({ pilot, row }: { pilot: Pilot; row: Row }) {
  if (row.lift === null || row.lift_low === null || row.lift_high === null || !pilot.control) return null;
  const be = row.break_even_lift;
  const marks = [0, row.lift_low, row.lift_high, be ?? 0];
  const lo = Math.min(...marks), hi = Math.max(...marks), pad = (hi - lo || 1) * 0.08;
  const x = (v: number) => ((v - lo + pad) / (hi - lo + 2 * pad)) * 100;
  return (
    <section className="card">
      <h2>What the test shows</h2>
      <div className="scroll"><table className="groups">
        <thead><tr><th>Group</th><th className="r">Counted</th><th className="r">{pilot.success_name}</th><th className="r">Share</th></tr></thead>
        <tbody>
          <tr><td>With the tool</td><td className="r">{pilot.ai.units.toLocaleString("en-US")}</td>
            <td className="r">{pilot.ai.successes.toLocaleString("en-US")}</td><td className="r">{pct(row.rate_ai)}</td></tr>
          <tr><td>Without the tool</td><td className="r">{pilot.control.units.toLocaleString("en-US")}</td>
            <td className="r">{pilot.control.successes.toLocaleString("en-US")}</td><td className="r">{pct(row.rate_control ?? 0)}</td></tr>
        </tbody>
      </table></div>
      <div className="range" role="img" aria-label={`Gain ${pts(row.lift)} points, low end ${pts(row.lift_low)}${be === null ? "" : `, break-even ${pts(be)}`}`}>
        <div className="axis" />
        <i className="zero" style={{ left: `${x(0)}%` }} title="No difference" />
        {be !== null && <i className="need" style={{ left: `${x(be)}%` }} title={`Pays from ${pts(be)} points`} />}
        <i className="span" style={{ left: `${x(row.lift_low)}%`, width: `${x(row.lift_high) - x(row.lift_low)}%` }}
          title={`Between ${pts(row.lift_low)} and ${pts(row.lift_high)} points`} />
        <i className="dot" style={{ left: `${x(row.lift)}%` }} title={`Measured ${pts(row.lift)} points`} />
      </div>
      <ul className="key">
        <li><i className="k-dot" />Measured gain: <b>{pts(row.lift)} points</b></li>
        <li><i className="k-span" />Low to high end: {pts(row.lift_low)} to {pts(row.lift_high)}</li>
        {be !== null && <li><i className="k-need" />Has to be above <b>{pts(be)} points</b> to pay for itself</li>}
        <li><i className="k-zero" />Zero: no difference</li>
      </ul>
    </section>
  );
}

interface Props {
  pilot: Pilot; row: Row; desk: Desk; review: Review; busy: boolean;
  commit: (d: Desk, what: string) => Promise<string | null>;
}

export function Detail({ pilot, row, desk, review, busy, commit }: Props) {
  const [form, setForm] = useState<Form>(() => toForm(pilot));
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { setForm(toForm(pilot)); setError(null); }, [pilot]);

  async function save() {
    try {
      const p = fromForm(form, pilot.id);
      setError(await commit(withPilot(desk, p), `New numbers for ${p.name}`));
    } catch (e) { setError((e as Error).message); }
  }
  return (
    <>
      <p><a href="#/">← Back to the quarter</a></p>
      <header className="detail-head">
        <h1>{pilot.name}</h1>
        <Badge decision={row.decision} />
        <span className="muted">{pilot.team}</span>
      </header>
      <p className="lead">{row.why}</p>
      <p className="lead"><b>Next:</b> {row.next_step}</p>
      {row.also.length > 0 && <div className="note"><b>After that, still open:</b>
        <ul>{row.also.map((t) => <li key={t}>{t}</li>)}</ul></div>}
      <Bridge pilot={pilot} row={row} />
      <Range pilot={pilot} row={row} />
      {row.break_even_margin !== null && row.decision !== "stop" && (
        <p className="note">At the low end it pays as long as an order leaves more than <b>${row.break_even_margin.toFixed(2)}</b> of margin.
          Today an order leaves ${review.order_margin.toFixed(2)}.</p>
      )}
      <section className="card">
        <h2>Change the pilot's numbers</h2>
        <PilotForm form={form} set={setForm} others={desk.pilots.filter((p) => p.id !== pilot.id)} />
        {error && <p className="error" role="alert">{error}</p>}
        <div className="buttons">
          <button className="primary" disabled={busy} onClick={save}>Save and recount</button>
          <button disabled={busy} onClick={async () => {
            const problem = await commit(withoutPilot(desk, pilot.id), `${pilot.name} removed`);
            if (problem) setError(problem); else location.hash = "#/";
          }}>Remove from the review</button>
        </div>
        {!error && row.net_low !== null && <p className="muted">Counted now: {usd(row.counted)}.</p>}
      </section>
    </>
  );
}
