import { useState } from "react";
import { money, post, type Loan, type State } from "./api";
import type { Run } from "./main";

export function Servicing({ state, run }: { state: State; run: Run }) {
  const loans = [...state.loans].sort((a, b) => b.days_past_due - a.days_past_due);
  const [ref, setRef] = useState(loans[0]?.ref);
  const loan = loans.find((l) => l.ref === ref) ?? loans[0];
  return (
    <div className="split">
      <section>
        <h2>Collections queue, oldest first</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Borrower</th><th className="num">Past due</th><th className="num">Days</th></tr></thead>
            <tbody>
              {loans.map((l) => (
                <tr key={l.ref} className={l.ref === loan.ref ? "picked" : ""}>
                  <td><button className="link" onClick={() => setRef(l.ref)}>{l.borrower}</button><small>{l.ref} · {l.school}</small></td>
                  <td className="num">{money(l.past_due)}</td>
                  <td className="num"><span className={`tag ${l.bucket === "current" ? "approved" : l.days_past_due < 30 ? "review" : "declined"}`}>
                    {l.bucket === "current" ? "current" : l.days_past_due}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <Detail key={loan.ref} loan={loan} run={run} />
    </div>
  );
}

function Detail({ loan, run }: { loan: Loan; run: Run }) {
  const [amount, setAmount] = useState((loan.installment / 100).toFixed(2));
  const [reference, setReference] = useState(`PAY-${loan.ref.slice(3)}-DESK`);
  const url = `/api/loans/${loan.ref}`;
  const go = (path: string, body: object = {}) =>
    run(async () => (await post<{ message: string }>(`${url}/${path}`, body)).message);
  return (
    <section>
      <h2>{loan.borrower} <small>{loan.ref} · {loan.program}</small></h2>
      <dl>
        <dt>Principal</dt><dd>{money(loan.principal)} ({money(loan.original)} disbursed)</dd>
        <dt>Interest due</dt><dd>{money(loan.interest)}</dd>
        <dt>Monthly installment</dt><dd>{money(loan.installment)} at {loan.rate}%</dd>
        <dt>Bucket</dt><dd>{loan.bucket === "current" ? "current" : `${loan.bucket} days`}</dd>
        <dt>Call attempts, last 7 days</dt><dd>{loan.attempts}</dd>
      </dl>
      <form className="box" onSubmit={(e) => { e.preventDefault(); go("payments", { cents: Math.round(Number(amount) * 100), reference }); }}>
        <label>Amount<input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
        <label>Processor reference<input value={reference} onChange={(e) => setReference(e.target.value)} /></label>
        <button>Post payment</button>
      </form>
      <button className="quiet" onClick={() => go("calls")}>Log call attempt</button>
      <button className="quiet" onClick={() => go("forbearance")}>Grant hardship forbearance</button>
      <h3>Ledger, newest first</h3>
      <div className="scroll">
        <table>
          <thead><tr><th>Date</th><th>Entry</th><th className="num">Amount</th><th className="num">Interest</th><th className="num">Principal</th></tr></thead>
          <tbody>
            {[...loan.lines].reverse().map((l, i) => (
              <tr key={i}><td>{l.on}</td><td>{l.what}</td><td className="num">{money(l.amount)}</td>
                <td className="num">{money(l.to_interest)}</td><td className="num">{money(l.to_principal)}</td></tr>
            ))}
            {loan.lines.length === 0 && <tr><td colSpan={5}>No payments yet. First installment due {loan.first_due}.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  );
}
