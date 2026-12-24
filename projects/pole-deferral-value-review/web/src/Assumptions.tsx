import { useState } from "react";
import type { Shared } from "./App";
import { send } from "./api";
import type { Assumptions } from "./types";
import { useLoad } from "./useLoad";
import { numberProblem } from "./view";

type Field = [key: string, label: string, unit: string];
const GROUPS: [string, string, Field[]][] = [
  ["Money", "The utility's own finance numbers belong here.", [
    ["discount_rate", "Discount rate", "%"], ["cost_growth", "Yearly growth of replacement cost", "%"], ["deferral_years", "Years a proven pole is deferred", "years"],
    ["reinforce_cost", "Cost of reinforcing one pole", "$"], ["reinforce_years", "Years a reinforcement lasts", "years"]]],
  ["Contract and books", "", [
    ["target_poles", "Replacements to defer", "poles"], ["target_date", "By", "date"], ["results_days", "Results within", "days"], ["closed_through", "Finance periods closed through", "date"]]],
  ["How far an unmeasured value may be off", "Used for the lowest and highest safety factor.", [
    ["circ_loss_pct_year", "Circumference: most loss per year of age", "%"], ["circ_over_pct", "Circumference: most above the class or drawing", "%"],
    ["shell_assumed_min_in", "Shell, assumed: thinnest", "in"], ["shell_drawing_pct", "Shell, from drawing", "± %"],
    ["span_drawing_pct", "Spans, from drawing", "± %"], ["span_assumed_pct", "Spans, assumed", "± %"],
    ["angle_drawing_deg", "Line angle, from drawing", "± degrees"], ["angle_assumed_deg", "Line angle, assumed", "± degrees"],
    ["tension_drawing_pct", "Tension, from drawing", "± %"], ["tension_assumed_pct", "Tension, assumed", "± %"],
    ["cable_drawing_pct", "Cable diameter, from drawing", "± %"], ["cable_assumed_pct", "Cable diameter, assumed", "± %"]]],
  ["Joining orders to poles", "", [
    ["position_m", "An order without a number may be this far from its pole", "m"], ["margin_m", "The next pole must be farther by", "m"], ["id_check_m", "A matching number is doubted beyond", "m"]]],
];
const SHARES = new Set(["discount_rate", "cost_growth"]);
const DATES = new Set(["target_date", "closed_through"]);
const WHOLE = new Set(["target_poles", "results_days"]);

export function AssumptionsPanel({ act, version }: Shared) {
  const [data, error] = useLoad<Assumptions>("/api/assumptions", version);
  const [edits, setEdits] = useState<Record<string, string>>({});
  if (!data) return error ? <p role="alert">{error}</p> : <p className="quiet">Loading…</p>;
  const now = (key: string) => {
    const v = data.values[key];
    return v === null ? "" : SHARES.has(key) ? String(+(Number(v) * 100).toFixed(4)) : String(v);
  };
  const changed = Object.entries(edits).filter(([k, v]) => v !== now(k));
  const wrong = Object.fromEntries(changed.filter(([k]) => !DATES.has(k)).map(([k, v]) => [k,
    numberProblem(v, data.limits[k], { percent: SHARES.has(k), whole: WHOLE.has(k), optional: k === "target_poles" })]));
  const ready = changed.length > 0 && !Object.values(wrong).some(Boolean);
  const save = async () => {
    if (!ready) return;
    const body = Object.fromEntries(changed.map(([k, v]) => [k, v.trim() === "" ? null : DATES.has(k) ? v : SHARES.has(k) ? Number(v) / 100 : Number(v)]));
    if (await act(() => send("/api/assumptions", body, "PUT"), () => "Saved. Everything was worked out again.")) setEdits({});
  };
  return (
    <form onSubmit={(e) => { e.preventDefault(); save(); }}>
      <h2>Assumptions</h2>
      <p>None of these came from a measurement or an invoice. Replace them with your own.</p>
      {GROUPS.map(([title, text, fields]) => (
        <fieldset key={title}><legend>{title}</legend>{text && <p className="quiet small">{text}</p>}
          <div className="fields">{fields.map(([key, label, unit]) => (
            <label key={key}><span>{label}</span><span className="with-unit">
              <input type={DATES.has(key) ? "date" : "text"} inputMode={DATES.has(key) ? undefined : "decimal"} value={edits[key] ?? now(key)} onChange={(e) => setEdits({ ...edits, [key]: e.target.value })} />{unit !== "date" && ` ${unit}`}</span>
              {wrong[key] && <span className="bad small" role="alert">{wrong[key]}</span>}</label>))}</div>
        </fieldset>
      ))}
      <div className="row"><button disabled={!ready}>Save assumptions</button>{changed.length > 0 && <button type="button" className="link" onClick={() => setEdits({})}>Undo</button>}</div>
      <p className="quiet small">New pole sizes come from typical values of the class tables. Rule values were read on {data.rules.read_on}. Check both against your current edition.</p>
    </form>
  );
}
