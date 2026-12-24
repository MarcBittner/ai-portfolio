import { Badge } from "./Calls";
import type { Action, Decision, Review, Team } from "./types";
import { actionFor, failuresText, hours, missingReason, signed } from "./view";

const VERB: Record<Action, string> = { widen: "Widen", hold: "Hold", narrow: "Narrow" };
const rate = (n: number, bad: number) => (n ? `${bad} of ${n} (${((100 * bad) / n).toFixed(1)}%)` : "none");

interface Props {
  team: Team; review: Review; decision?: Decision; busy: boolean; onDecide: (d: Decision) => void; onScope: (scope: number) => void;
}

export function Detail({ team: t, review, decision, busy, onDecide, onScope }: Props) {
  const c = t.compare;
  const chosen = actionFor(t, decision);
  const reason = decision?.reason ?? "";
  return (
    <section className="panel" aria-labelledby="team-title">
      <h2 id="team-title">{t.team} <Badge action={t.advice} /></h2>
      <p>{t.why}. {t.advice === "hold" ? `Stay at ${t.from.toLowerCase()}.` : `Go from ${t.from.toLowerCase()} to ${t.to.toLowerCase()}.`}</p>
      <p><label>Who uses AI-assisted coding today{" "}
        <select value={t.scope} disabled={busy} onChange={(e) => onScope(Number(e.target.value))}>
          {review.scopes.map((s, i) => <option key={s} value={i}>{s}</option>)}
        </select></label></p>

      <h3>Five checks</h3>
      <ul className="gates">
        {t.gates.map((g) => (
          <li key={g.key} className={g.ok ? "ok" : "no"}>
            <span className="mark">{g.ok ? "✓ Pass" : "✕ Fail"}</span><div><strong>{g.name}.</strong> {g.text}</div>
          </li>
        ))}
      </ul>
      {t.unreviewed_high_risk.length > 0 && <p className="ids">No independent reviewer: {t.unreviewed_high_risk.join(", ")}</p>}

      <h3>Change failure rate, like for like</h3>
      <div className="scroll"><table>
        <thead><tr><th>Risk and size</th><th>AI-assisted</th><th>Hand-written</th><th className="num">Gap</th><th className="num">Weight</th></tr></thead>
        <tbody>
          {c.cells.map((x) => (
            <tr key={x.risk + x.size}><td>{x.risk} risk, {x.size}</td><td>{rate(x.ai, x.ai_failed)}</td><td>{rate(x.hand, x.hand_failed)}</td>
              <td className="num">{signed(x.gap)}</td><td className="num">{x.weight}%</td></tr>
          ))}
        </tbody>
        <tfoot>
          <tr><td>All together, raw</td><td>{c.raw_ai === null ? "none" : `${c.raw_ai}%`}</td><td>{c.raw_hand === null ? "none" : `${c.raw_hand}%`}</td>
            <td className="num">{signed(c.raw_gap)}</td><td /></tr>
          <tr><td>Like for like</td><td colSpan={2}>{c.gap === null ? "nothing to compare" : `between ${signed(c.low)} and ${signed(c.high)}`}</td>
            <td className="num">{signed(c.gap)}</td><td /></tr>
        </tfoot>
      </table></div>
      <p className="small">Small is up to 100 changed lines, medium up to 400. A failed change led to a rollback, hotfix or incident.
        {" "}{c.too_young} changes from the last {review.failure_window} days are left out: they have not had time to fail.
        {c.ai_unmatched > 0 && ` ${c.ai_unmatched} AI-assisted changes have no hand-written match.`}
        {c.cycle_ai !== null && c.cycle_hand !== null && ` Median cycle time from open to merge: ${c.cycle_ai} h AI-assisted, ${c.cycle_hand} h hand-written. Speed does not change the advice.`}</p>

      <h3>Who reviews what, if you follow the advice</h3>
      <div className="scroll"><table>
        <thead><tr><th>Code area</th><th className="num">Needs a week</th><th>Reviewers</th><th className="num">Short</th><th className="num">Short if widened</th></tr></thead>
        <tbody>
          {t.areas.map((a) => (
            <tr key={a.area}><td>{a.area}</td><td className="num">{hours(a.need)}</td>
              <td>{a.readers.map((r) => `${r.name} ${hours(r.hours)}`).join(", ") || "nobody"}</td>
              <td className={a.short ? "num bad" : "num"}>{hours(a.short)}</td>
              <td className={a.short_after_widening ? "num bad" : "num"}>{hours(a.short_after_widening)}</td></tr>
          ))}
        </tbody>
      </table></div>

      <h3>Your call</h3>
      <fieldset className="choices" disabled={busy}>
        <legend className="hidden">Your call for {t.team}</legend>
        {(["narrow", "hold", "widen"] as const).filter((a) => t.options[a]).map((a) => {
          const o = t.options[a]!;
          return (
            <label key={a} className={a === chosen ? "on" : ""}>
              <input type="radio" name="call" checked={a === chosen} onChange={() => onDecide({ action: a === t.advice ? undefined : a, reason })} />
              <span><strong>{VERB[a]}</strong>{a === t.advice && " (advised)"}<br />{o.to}<br />
                {hours(o.need)} of review a week, {o.short ? <b className="bad">{hours(o.short)} not covered</b> : "all covered"}<br />
                Failed changes in two weeks, against writing the same by hand: {failuresText(o.extra_failures)}</span>
            </label>
          );
        })}
      </fieldset>
      {chosen !== t.advice && (
        <p><label>Reason for going against the advice (goes into the note)
          <textarea rows={2} disabled={busy} maxLength={400} value={reason} onChange={(e) => onDecide({ action: chosen, reason: e.target.value })} /></label>
          {missingReason(t, decision) && <span className="bad">At least ten characters are needed.</span>}</p>
      )}
    </section>
  );
}
