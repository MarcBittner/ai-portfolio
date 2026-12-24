import type { Form } from "./logic";
import type { Pilot } from "./types";

interface Props { form: Form; set: (f: Form) => void; others: Pilot[] }

export function PilotForm({ form, set, others }: Props) {
  const text = (k: string, label: string, hint = "") => (
    <label key={k}>
      <span>{label}</span>
      <input value={form[k] ?? ""} placeholder={hint} maxLength={300} onChange={(e) => set({ ...form, [k]: e.target.value })} />
    </label>
  );
  const number = (k: string, label: string, hint = "0") => (
    <label key={k}>
      <span>{label}</span>
      <input inputMode="decimal" value={form[k] ?? ""} placeholder={hint} maxLength={20}
        onChange={(e) => set({ ...form, [k]: e.target.value })} />
    </label>
  );
  const choice = (k: string, label: string, options: [string, string][]) => (
    <label key={k}>
      <span>{label}</span>
      <select value={form[k] ?? options[0][0]} onChange={(e) => set({ ...form, [k]: e.target.value })}>
        {options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
      </select>
    </label>
  );
  const hours = form.value_kind === "hours";
  return (
    <div className="form">
      <fieldset>
        <legend>What it is</legend>
        {text("name", "Pilot", "Name of the pilot")}
        {text("team", "Team that owns it", "For example Retention")}
        {text("unit_name", "Who or what is counted", "people")}
        {text("success_name", "What counts as a success", "successes")}
        {number("claim", "Claimed a year, $")}
        {text("claim_basis", "How the team got to that claim")}
      </fieldset>
      <fieldset>
        <legend>The test</legend>
        {choice("comparison", "Comparison", [["none", "Nobody was left without it"], ["before", "One period against another"],
          ["random", "Random group without the tool"]])}
        <span />
        {number("ai_units", "Counted with the tool", "")}
        {number("control_units", "Counted without the tool", "")}
        {number("ai_successes", "Successes with the tool", "")}
        {number("control_successes", "Successes without the tool", "")}
        {number("ai_giveaways", "Discounts, refunds, ad spend with, $")}
        {number("control_giveaways", "Discounts, refunds, ad spend without, $")}
      </fieldset>
      <fieldset>
        <legend>What a success is worth</legend>
        {number("annual_units", "Volume a year at full use", "")}
        {choice("value_kind", "It brings", [["orders", "Orders"], ["hours", "Hours of work saved"]])}
        {hours ? <>
          {number("minutes_per_success", "Minutes saved per success", "")}
          {number("hourly_cost", "Cost of an hour, $", "")}
          {number("budget_cut", "Budget really cut a year, $")}
        </> : number("orders_per_success", "Orders per success in 12 months", "not known")}
        {choice("takes_from", "Works on people left over by", [["", "No other pilot"],
          ...others.map((p): [string, string] => [p.id, p.name])])}
      </fieldset>
      <fieldset>
        <legend>What it costs and what may go wrong</legend>
        {number("run_cost", "Running cost a year, $")}
        {number("setup_cost", "One-off cost, $")}
        {number("build_weeks", "Build weeks")}
        {text("safety_name", "Safety rule, if there is one", "none")}
        {form.safety_name?.trim() ? <>
          {number("safety_checked", "Results checked by a person", "")}
          {number("safety_bad", "Results that broke the rule", "")}
          {number("safety_limit_pct", "Most allowed, %", "")}
        </> : null}
      </fieldset>
    </div>
  );
}
