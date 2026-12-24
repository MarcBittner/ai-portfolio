import { useEffect, useState } from "react";
import { count, hours, money, type After, type Plan, type Review } from "./api";

const STARTS = ["07:00", "08:00", "09:00", "10:00", "11:00", "12:00"];

type Props = { r: Review; plan: Plan; set: (p: Partial<Plan>) => void; start: (name: string, at: string | null) => void };

export function PlanEditor({ r, plan, set, start }: Props) {
  const pages = Object.entries(r.pages);
  return (
    <section>
      <h2>Your plan in detail</h2>
      <div className="grid">
        <div><h3>When your people start</h3>
          {r.team.map((p) => (
            <label key={p.name} className="inline"><span>{p.name}</span>
              <select value={plan.starts[p.name] ?? p.usual} onChange={(e) => start(p.name, e.target.value === p.usual ? null : e.target.value)}>
                {[...new Set([p.usual, ...STARTS])].sort().map((h) => <option key={h}>{h}</option>)}</select></label>))}
          <p className="hint">In their own time zone. The length of the day stays the same.</p></div>
        <div><h3>What you can buy</h3>
          <label className="inline"><input type="checkbox" checked={plan.desk} onChange={(e) => set({ desk: e.target.checked })} /><span>Outside desk, 08:00 to 14:00 in London, {money(r.costs.desk)} a year</span></label>
          <label className="inline"><input type="checkbox" checked={plan.hire} onChange={(e) => set({ hire: e.target.checked })} /><span>Specialist in London, 09:00 to 17:00, {money(r.costs.hire)} a year</span></label>
          <label>After hours
            <select value={plan.after} onChange={(e) => set({ after: e.target.value as After })}>
              <option value="none">Nobody answers</option><option value="team">Own on-call rota, {money(r.costs.team)} a year</option>
              <option value="vendor">Outside night line, {money(r.costs.vendor)} a year</option></select></label>
          <Num label="Page somebody when a problem blocks this many people" value={plan.page_people} min={1} max={100000} whole set={(v) => set({ page_people: v })} />
          <p className="hint">{plan.after === "team" ? `${pages.length ? `Pages in this log: ${pages.map(([n, c]) => `${n} ${c}`).join(", ")}.` : "No page in this log."} Each person on the rota takes one week in turn. After a page the person rests 11 hours, so the next day starts later.`
            : "A page goes out at any hour when nobody at work may take the ticket."}</p></div>
        <div><h3>What you call good enough</h3>
          <Num label="Lost hours a week per 100 staff, at most" value={plan.goal} min={0} max={5000} set={(v) => set({ goal: v })} />
          <Num label="Budget a year" value={plan.budget} min={0} max={100000000} set={(v) => set({ budget: v })} />
          <Num label="First reply within, in working hours" value={plan.reply_hours} min={0.5} max={80} set={(v) => set({ reply_hours: v })} /></div>
      </div>
      <h3>Two rules, and what each one costs</h3>
      <div className="two">
        <article><b>Nobody outside opens donor records</b>
          <p>{!r.rules.outside ? "Costs nothing yet: no outside firm is in your plan."
            : r.rules.donorHours > 0 ? `Holding it costs ${hours(r.rules.donorHours)} in ${count(r.weeks, "week")}. Without it, an outside firm would open donor records ${count(r.rules.donorTickets, "time")}. Hold it.`
            : `Holding it costs no time in this log. Without it, an outside firm would open donor records ${count(r.rules.donorTickets, "time")}. Hold it.`}</p>
          {r.rules.outside && <button onClick={() => set({ vendor_donor: !plan.vendor_donor })}>{plan.vendor_donor ? "Hold the donor rule again" : "See the plan without the donor rule"}</button>}</article>
        <article><b>You approve each new app, once a day at 16:00</b>
          <p>At 16:00 in the time zone of {r.team[0].name}. For all apps it costs {hours(r.rules.approvalHours)} more in {count(r.weeks, "week")} than for donor apps only. {r.rules.donorApps} of {count(r.rules.apps, "request")} touched donor records.
            {r.rules.approvalHours >= 1 && r.rules.donorApps < r.rules.apps && " Let this one go for the rest."}</p>
          <button onClick={() => set({ approval: plan.approval === "all" ? "donor" : "all" })}>{plan.approval === "all" ? "Approve only apps with donor records" : "Approve all new apps again"}</button></article>
      </div>
    </section>
  );
}

function Num({ label, value, min, max, whole, set }: { label: string; value: number; min: number; max: number; whole?: boolean; set: (v: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const valid = (t: string) => { const n = Number(t); return t.trim() !== "" && n >= min && n <= max && (!whole || Number.isInteger(n)); };
  return (
    <label>{label}<input type="number" inputMode="decimal" min={min} max={max} step={whole ? 1 : "any"} value={text} aria-invalid={!valid(text)}
      onChange={(e) => { setText(e.target.value); if (valid(e.target.value)) set(Number(e.target.value)); }} />
      {!valid(text) && <small className="warn">{whole ? "A whole number" : "A number"} from {min} to {money(max)}. Still using {money(value)}.</small>}</label>
  );
}
