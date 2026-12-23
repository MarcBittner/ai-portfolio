import { useState } from "react";
import { call } from "./api";
import { money } from "./format";
import type { Case, Check } from "./types";

const STATUS: Record<Case["incomeStatus"], string> = {
  VERIFIED_PAYROLL: "Verified by payroll",
  VERIFIED_BANK: "Verified from bank deposits",
  VARIABLE: "Variable pay, counted at its lower quarter",
  STOPPED: "Paycheck stopped arriving",
  NOT_FOUND: "No paycheck found",
};

const LABEL: Record<Check["code"], string> = {
  PAYCHECK: "Repeating paycheck", INCOME: "Monthly income", OVERDRAFT: "Overdrawn days", CUSHION: "Balance on payday",
};

export function Member({ data, onChange }: { data: Case; onChange: (next: Case) => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const d = data.decision;

  async function act(path: string, headers?: Record<string, string>) {
    setBusy(true);
    setError("");
    try {
      onChange(await call<Case>(`/api/members/${data.id}/${path}`, { method: "POST", headers }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel">
      <p className="muted">{data.id} · {data.profile} · balance {money(data.balanceCents)} on {data.asOf}</p>
      {data.question && <blockquote>“{data.question}”</blockquote>}
      <h2 className={d.approved ? "ok" : "no"}>
        {d.approved ? `Approved for ${money(d.amountCents)}, repaid ${d.repayOn}` : "Declined"}
      </h2>
      <div className="scroll">
        <table>
          <thead><tr><th>Check</th><th>What we saw</th><th>Needed</th><th>Result</th></tr></thead>
          <tbody>
            {d.checks.map((c) => (
              <tr key={c.code}>
                <td>{LABEL[c.code]}</td><td>{c.measured}</td><td>{c.needed}</td>
                <td className={c.passed ? "ok" : "no"}>{c.passed ? "Pass" : "Fail"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="actions">
        <button disabled={busy || data.payrollConnected} onClick={() => act("payroll")}>
          {data.payrollConnected ? "Payroll connected" : "Connect payroll"}
        </button>
        {d.approved && (
          <button className="primary" disabled={busy || !!data.advance}
            onClick={() => act("advance", { "Idempotency-Key": `${data.id}-${data.asOf}` })}>
            {data.advance ? `${money(data.advance.amountCents)} sent` : `Send ${money(d.amountCents)}`}
          </button>
        )}
      </div>
      {error && <p className="error" role="alert">{error}</p>}

      <h3>Reply to the member</h3>
      <pre className="reply">{data.reply}</pre>
      <button onClick={() => navigator.clipboard.writeText(data.reply).then(() => setCopied(true))}>
        {copied ? "Copied" : "Copy reply"}
      </button>

      <h3>Income: {STATUS[data.incomeStatus]}</h3>
      {data.pay ? (
        <p>
          {money(data.pay.typicalCents)} every {data.pay.frequencyDays} days, {money(data.monthlyCents)} a month.
          Next payday {data.pay.nextPay}. Source: {data.pay.name}.
        </p>
      ) : <p>No deposit repeats often enough to call it pay. Three are needed.</p>}
      <Deposits title="Deposits counted as pay" rows={data.pay?.deposits ?? []} />
      <Deposits title="Deposits not counted" rows={data.ignored} />
    </section>
  );
}

function Deposits({ title, rows }: { title: string; rows: Case["ignored"] }) {
  if (!rows.length) return null;
  return (
    <details>
      <summary>{title} ({rows.length})</summary>
      <div className="scroll">
        <table>
          <tbody>
            {rows.map((t, i) => (
              <tr key={i}><td>{t.posted}</td><td>{t.description}</td><td className="num">{money(t.amountCents)}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
