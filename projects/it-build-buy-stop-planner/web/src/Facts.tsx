import { useEffect, useState } from "react";
import { MONTHS, needsAgreement, news, type Inputs } from "./plan";

interface Props { inputs: Inputs; busy: boolean; change: (part: Partial<Inputs>, what: string, goToAnswer?: boolean) => void; reset: () => void }

/** A number field that may be empty while somebody types; only a valid number is passed on. */
function NumberField({ label, value, max, step = 1, set }: { label: string; value: number; max: number; step?: number; set: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text);
  const bad = text.trim() === "" || !Number.isFinite(n) || n < 0 || n > max || (step === 1 && !Number.isInteger(n));
  return (
    <label>{label}
      <input inputMode="numeric" value={text} aria-invalid={bad} onChange={(e) => {
        setText(e.target.value);
        const v = Number(e.target.value);
        if (e.target.value.trim() !== "" && Number.isFinite(v) && v >= 0 && v <= max && (step !== 1 || Number.isInteger(v)) && v !== value) set(v);
      }} />
      {bad && <small className="bad">0 to {max.toLocaleString("en-US")}</small>}
    </label>
  );
}

export function Facts({ inputs, busy, change, reset }: Props) {
  const gone = inputs.people.findIndex((p) => p.leaves_after !== null);
  const leave = (index: number, after: number) => change(
    { people: inputs.people.map((p, i) => ({ ...p, leaves_after: i === index ? after : null })) },
    index < 0 ? "Nobody leaves" : `${inputs.people[index].name} leaves ${after ? `after month ${after}` : "now"}`,
  );
  const gated = inputs.items.filter(needsAgreement);
  return (
    <section className="facts" aria-labelledby="facts">
      <h2 id="facts">What has changed this week?</h2>
      <div className="news">
        {news(inputs).map((n) => <button key={n.label} className="quiet" disabled={busy} onClick={() => change(n.part, n.what)}>{n.label}</button>)}
      </div>
      <p className="dim">Or set each fact yourself.</p>
      <div className="fields">
        {gated.map((i) => (
          <label key={i.id}>Vendor’s health-data agreement: {i.title}
            <select value={i.agreement ?? ""} onChange={(e) => {
              const month = e.target.value ? Number(e.target.value) : null;
              change({ items: inputs.items.map((x) => (x.id === i.id ? { ...x, agreement: month } : x)) }, `${i.title}: agreement ${month ? `in force from month ${month}` : "not signed"}`);
            }}>
              <option value="">Not signed</option>
              {MONTHS.map((m) => <option key={m} value={m}>In force from month {m}</option>)}
            </select>
          </label>
        ))}
        <label>Who leaves the team?
          <select value={gone} onChange={(e) => leave(Number(e.target.value), gone >= 0 ? inputs.people[gone].leaves_after! : 1)}>
            <option value={-1}>Nobody</option>
            {inputs.people.map((p, i) => <option key={i} value={i}>{p.name.toLowerCase().includes(p.skill) ? p.name : `${p.name} (${p.skill})`}</option>)}
          </select>
        </label>
        {gone >= 0 && (
          <label>Last month at work
            <select value={inputs.people[gone].leaves_after!} onChange={(e) => leave(gone, Number(e.target.value))}>
              <option value={0}>Leaves now</option>
              {MONTHS.slice(0, 5).map((m) => <option key={m} value={m}>Month {m}</option>)}
            </select>
          </label>
        )}
        <NumberField label="New hires in the company, a month" value={inputs.hires} max={500} set={(n) => change({ hires: n }, `${n} new hires a month`, false)} />
        <NumberField label="Extra money, twelve months ($)" value={inputs.budget} max={5000000} step={0.01} set={(n) => change({ budget: n }, `Extra money $${n.toLocaleString("en-US")}`, false)} />
        <label className="check"><input type="checkbox" checked={inputs.contractor} onChange={(e) => change({ contractor: e.target.checked }, e.target.checked ? "A contractor fills gaps" : "No contractor")} /> A contractor may fill gaps, ${inputs.contractor_rate} an hour, up to {inputs.contractor_hours} hours a month per skill</label>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </div>
    </section>
  );
}
