import { useState, type FormEvent } from "react";
import { call } from "./api";
import { interval, money, percent } from "./format";
import type { Report, Rule, Totals } from "./types";

export function RuleTest() {
  const [form, setForm] = useState({ income: 1100, negative: 3, cushion: 50, share: 15 });
  const [report, setReport] = useState<Report>();
  const [error, setError] = useState("");

  const field = (key: keyof typeof form, label: string) => (
    <label>
      {label}
      <input type="number" min={0} value={form[key]}
        onChange={(e) => setForm({ ...form, [key]: Number(e.target.value) })} />
    </label>
  );

  async function run(e: FormEvent) {
    e.preventDefault();
    setError("");
    const rule: Rule = {
      minMonthlyCents: form.income * 100, maxNegativeDays: form.negative,
      cushionCents: form.cushion * 100, maxPercentOfPay: form.share,
    };
    try {
      setReport(await call<Report>("/api/experiment", { method: "POST", body: JSON.stringify(rule) }));
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <section className="panel">
      <h2>Would a looser rule help members, and what would it cost?</h2>
      <p className="muted">
        Live rule: income $1,400 a month, at most 3 overdrawn days, $50 cushion, up to 15% of a paycheck.
        Change a value and run it against every member.
      </p>
      <form onSubmit={run} className="rule">
        {field("income", "Minimum monthly income ($)")}
        {field("negative", "Most overdrawn days in 60")}
        {field("cushion", "Cushion left after repaying ($)")}
        {field("share", "Most of one paycheck (%)")}
        <button className="primary">Run test</button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      {report && (
        <>
          <p className="verdict" role="status">{report.verdict}</p>
          <h3>Replay: every member under both rules</h3>
          <Compare live={report.replayLive} candidate={report.replayCandidate} />
          <p>{report.newlyApproved.length} members newly approved, {report.newlyDeclined.length} newly declined.</p>
          <h3>Split test: half the members get each rule</h3>
          <Compare live={report.armLive} candidate={report.armCandidate} />
          <p>Approval rate: {interval(report.approval)}.<br />Late repayment: {interval(report.late)}.</p>
        </>
      )}
    </section>
  );
}

function Compare({ live, candidate }: { live: Totals; candidate: Totals }) {
  const rows: [string, (t: Totals) => string | number][] = [
    ["Members", (t) => t.members],
    ["Approved", (t) => `${t.approved} (${percent(t.approved, t.members)})`],
    ["Repaid late", (t) => `${t.late} (${percent(t.late, t.approved)})`],
    ["Advanced", (t) => money(t.advancedCents)],
    ["Of that, late", (t) => money(t.lateCents)],
  ];
  return (
    <div className="scroll">
      <table>
        <thead><tr><th></th><th>Live rule</th><th>New rule</th></tr></thead>
        <tbody>
          {rows.map(([name, value]) => (
            <tr key={name}><td>{name}</td><td>{value(live)}</td><td>{value(candidate)}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
