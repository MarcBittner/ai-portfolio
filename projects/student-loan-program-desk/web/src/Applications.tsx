import { useState } from "react";
import { label, money, post, type Application, type State } from "./api";
import type { Run } from "./main";

export function Applications({ state, run }: { state: State; run: Run }) {
  const [ref, setRef] = useState(state.applications[0]?.ref);
  const app = state.applications.find((a) => a.ref === ref) ?? state.applications[0];
  return (
    <div className="split">
      <section>
        <h2>Application intake</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Applicant</th><th className="num">Asked</th><th>Status</th></tr></thead>
            <tbody>
              {state.applications.map((a) => (
                <tr key={a.ref} className={a.ref === app.ref ? "picked" : ""}>
                  <td><button className="link" onClick={() => setRef(a.ref)}>{a.applicant}</button><small>{a.ref} · {a.school}</small></td>
                  <td className="num">{money(a.facts.requested)}</td>
                  <td><span className={`tag ${a.status}`}>{label(a.status)}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <Detail key={app.ref} app={app} run={run} bookDate={state.book_date} />
    </div>
  );
}

function Detail({ app, run, bookDate }: { app: Application; run: Run; bookDate: string }) {
  const [on, setOn] = useState(bookDate);
  const [why, setWhy] = useState("");
  const f = app.facts;
  const d = app.decision;
  const url = `/api/applications/${app.ref}`;
  const go = (path: string, body: object = {}) => run(async () => { await post(`${url}/${path}`, body); });
  const t = d?.disclosure;
  return (
    <section>
      <h2>{app.applicant} <small>{app.ref} · {app.program}</small></h2>
      <dl>
        <dt>State</dt><dd>{f.state}</dd>
        <dt>Enrollment</dt><dd>{f.enrollment.replace(/_/g, " ")}</dd>
        <dt>Cost of attendance</dt><dd>{money(f.cost_of_attendance)}</dd>
        <dt>Other aid</dt><dd>{money(f.other_aid)}</dd>
        <dt>Requested</dt><dd>{money(f.requested)}</dd>
        <dt>Credit score</dt><dd>{f.credit_score}{f.cosigner_score ? ` (cosigner ${f.cosigner_score})` : ""}</dd>
        <dt>Debt to income</dt><dd>{f.debt_to_income}%</dd>
      </dl>
      {!d && <button onClick={() => go("decide")}>Run decision</button>}
      {d && (
        <>
          <h3>Decision: <span className={`tag ${d.outcome}`}>{label(d.outcome)}</span>{d.amount > 0 && ` ${money(d.amount)}`}
            <small> program version {d.program_version}</small></h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Rule</th><th>Result</th><th>Evidence</th></tr></thead>
              <tbody>
                {d.checks.map((c) => (
                  <tr key={c.rule}><td>{c.rule}</td><td><span className={`tag ${c.result}`}>{c.result}</span></td><td>{c.detail}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          {d.review_note && <p>Reviewer note: {d.review_note}</p>}
        </>
      )}
      {app.status === "review" && (
        <div className="box">
          <label>What you checked<input value={why} onChange={(e) => setWhy(e.target.value)} /></label>
          <button onClick={() => go("review", { approve: true, note: why })}>Approve</button>
          <button className="quiet" onClick={() => go("review", { approve: false, note: why })}>Decline</button>
        </div>
      )}
      {d && d.outcome === "declined" && (
        <div className="box letter">
          <h3>Adverse action notice (draft)</h3>
          <p>Dear {app.applicant}, we cannot approve your application for the {app.program}. The principal reasons are:</p>
          <ul>{d.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
          <p>Federal law bars creditors from discriminating on a prohibited basis. A real notice adds the agency and
            credit bureau details that Regulation B and the FCRA require.</p>
        </div>
      )}
      {t && (
        <div className="box">
          <h3>Truth in Lending disclosure</h3>
          <dl className="tila">
            <dt>Annual percentage rate</dt><dd>{t.apr.toFixed(3)}%</dd>
            <dt>Finance charge</dt><dd>{money(t.finance_charge)}</dd>
            <dt>Amount financed</dt><dd>{money(t.amount_financed)}</dd>
            <dt>Total of payments</dt><dd>{money(t.total_of_payments)}</dd>
          </dl>
          <p>{t.payments} payments of {money(t.monthly_payment)}, starting after {t.deferral_months} months of deferment.
            Deferment interest of {money(t.deferred_interest)} is added to principal. Interest rate {t.interest_rate}%, origination fee {money(t.origination_fee)}.</p>
        </div>
      )}
      {app.status === "approved" && <button onClick={() => go("accept")}>Record borrower acceptance</button>}
      {app.status === "accepted" && (
        <>
          <button disabled={app.self_certified} onClick={() => go("self-certify")}>
            {app.self_certified ? "Self-certification on file" : "Record self-certification"}
          </button>
          <button onClick={() => go("final-disclosure")}>Send final disclosure</button>
        </>
      )}
      {app.status === "final_sent" && (
        <div className="box">
          <p>The borrower may cancel without penalty. Earliest disbursement: <b>{app.earliest_disbursement}</b>.</p>
          <label>Disbursement date<input type="date" value={on} onChange={(e) => setOn(e.target.value)} /></label>
          <button onClick={() => go("disburse", { on })}>Disburse</button>
        </div>
      )}
      {app.status === "disbursed" && <p>Disbursed. The loan is now under Servicing and collections.</p>}
      {app.history.length > 0 && (
        <><h3>Audit trail</h3><ul>{app.history.map((h, i) => <li key={i}><b>{h.action}</b>: {h.detail}</li>)}</ul></>
      )}
    </section>
  );
}
