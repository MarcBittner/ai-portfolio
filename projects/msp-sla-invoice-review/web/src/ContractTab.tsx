import { useState } from "react";
import type { Contract, Result, ReviewTerms, Work } from "./types";

interface Props { result: Result; work: Work; update: (w: Work, wait?: number) => void }

const NUMBERS: [keyof Contract, string][] = [
  ["sla_target", "Service level, %"], ["question_grace", "Question may precede a pause by, minutes"],
  ["reopen_days", "Reopen period, days"], ["dispute_days", "Dispute period, days"],
  ["misses_for_exit", "Missed months that allow an exit"], ["window_months", "Counted over, months"],
  ["notice_days", "Notice before renewal, days"], ["exit_fee_percent", "Exit fee, % of remaining fees"],
];

export default function ContractTab({ result, work, update }: Props) {
  const { contract, review } = work;
  const terms = (patch: Partial<Contract>) => update({ ...work, contract: { ...contract, ...patch } }, 400);
  const dates = (patch: Partial<ReviewTerms>) => update({ ...work, review: { ...review, ...patch } }, 400);
  const d = result.decision;
  const months = [...contract.history.filter((h) => h.month !== review.period).map((h) => ({ ...h, now: false })),
    ...(d.rate === null ? [] : [{ month: review.period, rate: d.rate, now: true }])]
    .sort((a, b) => a.month.localeCompare(b.month));
  return (
    <section>
      <h3>{d.headline}</h3>
      <p>{d.why}</p>
      <div className="scroll">
        <table className="months">
          <thead><tr><th>Month</th><th>Service level</th><th>Against {contract.sla_target}%</th></tr></thead>
          <tbody>{months.map((m) => (
            <tr key={m.month}><td>{m.month}</td><td>{m.rate}%{m.now && " (this review)"}</td>
              <td><b className={`tag ${d.misses.includes(m.month) ? "missed" : "met"}`}>
                {d.misses.includes(m.month) ? "Missed" : m.rate < contract.sla_target ? "Too old to count" : "Reached"}</b></td></tr>
          ))}</tbody>
        </table>
      </div>
      <h3>Change a term and the advice follows</h3>
      <div className="fields">
        <DateField name="Review date" value={review.today} set={(today) => dates({ today })} />
        <DateField name="Invoice date" value={review.invoice_date} set={(invoice_date) => dates({ invoice_date })} />
        <DateField name="Renewal date" value={contract.renewal_date} set={(renewal_date) => terms({ renewal_date })} />
        {NUMBERS.map(([key, name]) => (
          <NumberField key={key} name={name} value={contract[key] as number} set={(n) => terms({ [key]: n })} />
        ))}
      </div>
      <h3>Targets</h3>
      <div className="scroll">
        <table>
          <thead><tr><th>Priority</th><th>First response, minutes</th><th>Resolution, minutes</th><th>Clock</th></tr></thead>
          <tbody>{Object.entries(contract.targets).map(([p, t]) => (
            <tr key={p}><td>{p}</td>
              {(["response", "resolution"] as const).map((k) => (
                <td key={k}><NumberField label={`${p} ${k}, minutes`} value={t[k]}
                  set={(n) => terms({ targets: { ...contract.targets, [p]: { ...t, [k]: n } } })} /></td>
              ))}
              <td>{t.around_the_clock ? "Around the clock" : `Support hours, ${contract.support_start.slice(0, 5)} to ${contract.support_end.slice(0, 5)}`}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      <h3>Service credit</h3>
      <div className="scroll">
        <table>
          <thead><tr><th>Service level below, %</th><th>Credit, % of recurring fees</th></tr></thead>
          <tbody>{contract.credit_tiers.map((t, i) => (
            <tr key={i}>{(["below", "credit"] as const).map((k) => (
              <td key={k}><NumberField label={`Tier ${i + 1} ${k}`} value={t[k]}
                set={(n) => terms({ credit_tiers: contract.credit_tiers.map((x, j) => (j === i ? { ...x, [k]: n } : x)) })} /></td>
            ))}</tr>
          ))}</tbody>
        </table>
      </div>
      <p className="muted">Rates, holidays, support hours, work orders and earlier months are in the contract file under Your files.</p>
    </section>
  );
}

function DateField({ name, value, set }: { name: string; value: string; set: (v: string) => void }) {
  return <label>{name}<input type="date" value={value} onChange={(e) => e.target.value && set(e.target.value)} /></label>;
}

function NumberField({ name, label, value, set }: { name?: string; label?: string; value: number; set: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  const good = text.trim() !== "" && Number.isFinite(Number(text));
  const input = (
    <input inputMode="decimal" value={text} aria-label={label} aria-invalid={!good}
      onChange={(e) => {
        setText(e.target.value);
        const n = Number(e.target.value);
        if (e.target.value.trim() !== "" && Number.isFinite(n)) set(n);
      }} />
  );
  return <>{name ? <label>{name}{input}</label> : input}{!good && <em>Not a number; still using {value}.</em>}</>;
}
