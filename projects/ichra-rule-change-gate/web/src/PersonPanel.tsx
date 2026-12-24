import type { Report, RowState } from "./core/gate";
import { dollars, harborLimit, planYear, RULES, YEARS } from "./core/rulebook";
import type { Break, Outcome, Quote } from "./core/types";

const FIELDS: [string, (q: Quote) => string][] = [
  ["Self-only allowance", (q) => dollars(q.selfAllowance)],
  ["Total allowance", (q) => dollars(q.allowance)],
  ["Their share of the silver plan", (q) => dollars(q.requiredShare)],
  ["Offer is affordable", (q) => (q.affordable ? `yes, by ${q.harbor}` : "no")],
  ["Employer pays", (q) => dollars(q.employerPays)],
  ["Payroll takes", (q) => (q.deduction ? `${dollars(q.deduction)} ${q.deductionTax}` : dollars(0))],
];

const cell = (o: Outcome, f: (q: Quote) => string) => {
  if ("error" in o) return "no answer";
  try {
    return f(o.quote);
  } catch {
    return "unusable";
  }
};

export function PersonPanel({ row, report, kept, onKeep }: { row: RowState; report: Report; kept: (b: Break) => boolean; onKeep: (b: Break) => void }) {
  const { person, plan } = row;
  const pct = `${(YEARS[planYear(plan)].percentTimes100 / 100).toFixed(2)}%`;
  return (
    <section className="panel" id="person" aria-labelledby="person-title">
      <h2 id="person-title">{person.id}</h2>
      <p>
        Age {person.age}, {person.payType === "hourly" ? `${dollars(person.pay)} an hour` : `${dollars(person.pay)} a month`}, {person.dependents} {person.dependents === 1 ? "dependent" : "dependents"},{" "}
        {person.market}-Exchange plan at {dollars(person.premium)}. {plan.employer}, {plan.className.toLowerCase()}.
      </p>
      {row.breaks.map((b) => (
        <div className="finding" key={b.rule + b.people.join()}>
          <strong>{RULES[b.rule].name}</strong>
          <p>{b.message}</p>
          {b.exposure > 0 && <p>If this person claims a premium tax credit and the employer has 50 or more full-time staff, it can owe up to {dollars(b.exposure)} for the year.</p>}
          <p className="note">{RULES[b.rule].source}</p>
          {report.newBreaks.includes(b) && (
            <button onClick={() => onKeep(b)} disabled={kept(b)}>{kept(b) ? "Kept as a test" : "Keep as a test"}</button>
          )}
        </div>
      ))}
      <div className="scroll">
        <table>
          <thead><tr><th>Quote for one month</th><th>Today</th><th>Proposed</th></tr></thead>
          <tbody>
            {FIELDS.map(([name, f]) => {
              const [a, b] = [cell(row.before, f), cell(row.after, f)];
              return <tr key={name} className={a === b ? "" : "moved"}><th scope="row">{name}</th><td>{a}</td><td>{b}</td></tr>;
            })}
          </tbody>
        </table>
      </div>
      <h3>The rule book's own limits</h3>
      <div className="scroll">
        <table>
          <tbody>
            <tr><th scope="row">Lowest cost silver plan at this age</th><td>{dollars(person.silverPremium)}</td></tr>
            <tr><th scope="row">Poverty line, {pct} of one month</th><td>{dollars(harborLimit("poverty line", person, plan))}</td></tr>
            <tr>
              <th scope="row">Rate of pay, {person.payType === "hourly" ? `${dollars(person.pay)} × 130 hours × ${pct}` : `${dollars(person.pay)} × ${pct}`}</th>
              <td>{dollars(harborLimit("rate of pay", person, plan))}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  );
}
