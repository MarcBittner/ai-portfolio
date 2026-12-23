import { money, type State } from "./api";

export function Reports({ state }: { state: State }) {
  const reasons = Object.entries(state.decline_reasons);
  return (
    <section>
      <h2>School portfolio report</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>School</th><th className="num">Loans</th><th className="num">Disbursed</th><th className="num">Capitalized interest</th><th className="num">Principal repaid</th>
            <th className="num">Outstanding</th><th className="num">30+ days late</th><th className="num">Tie-out difference</th></tr></thead>
          <tbody>
            {state.report.map((r) => (
              <tr key={r.school}><td>{r.school}<small>{r.program}</small></td><td className="num">{r.loans}</td>
                <td className="num">{money(r.disbursed)}</td><td className="num">{money(r.capitalized)}</td><td className="num">{money(r.repaid)}</td>
                <td className="num">{money(r.outstanding)}</td><td className="num">{money(r.late_30)} ({r.late_30_pct}%)</td>
                <td className="num">{money(r.difference)}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>Tie-out: disbursed plus capitalized interest, less principal repaid, less outstanding, rebuilt from the ledger. It should be zero.</p>
      <p><a href="/api/report.csv">Download CSV</a></p>
      <h3>Decline reasons given</h3>
      {reasons.length === 0 ? <p>No declines yet. Run a decision under Applications.</p>
        : <ul>{reasons.map(([r, n]) => <li key={r}>{r}: {n}</li>)}</ul>}
    </section>
  );
}
