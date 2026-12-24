import type { Money, Plan } from "./engine/plan";
import type { Proof, ProofRow } from "./engine/proof";

const GATE = { "no-go": "No-go", exceptions: "Go, with exceptions to sign off", go: "Go" };
const RESULT: Record<ProofRow["result"], string> = { ties: "ties", differs: "differs", missing: "missing", held: "held back", archive: "not loaded" };
const FIRST = { differs: 0, missing: 1, held: 2, ties: 3, archive: 4 };

export function ProofView({ proof, plan, money, ran }: { proof: Proof; plan: Plan; money: Money; ran: boolean }) {
  const { totals: t } = proof;
  const rows = [...proof.rows].sort((a, b) => FIRST[a.result] - FIRST[b.result]);
  const gap = (a: number, b: number) => (a === b ? "0" : `${b > a ? "+" : "−"} ${money(Math.abs(b - a))}`);
  return (
    <section>
      <div className={`gate ${proof.gate}`}>
        <h2>{GATE[proof.gate]}</h2>
        {proof.blockers.length > 0 && <ul>{proof.blockers.map((b) => <li key={b}>{b}</li>)}</ul>}
        {proof.gate !== "no-go" && <p>All deals tie to the old records: {money(t.podRoom)} left to spend and {money(t.podOpen)} of open orders.</p>}
        {!ran && <p>Run the test load to fill the test load columns.</p>}
      </div>
      {proof.exceptions.length > 0 && <>
        <h3>To sign off</h3>
        <ul className="stay">{proof.exceptions.map((e) => <li key={e.id + e.text}><b>{e.id}, {plan.deals.find((d) => d.id === e.id)?.title}:</b> {e.text}.</li>)}</ul>
      </>}
      {(plan.totals.toInvoice > 0 || plan.totals.stays > 0) && <>
        <h3>Left for the old system</h3>
        <ul className="stay">
          {plan.totals.toInvoice > 0 && <li>{money(plan.totals.toInvoice)} received and not invoiced. Invoice it there before cutover.</li>}
          {plan.totals.stays > 0 && <li>{money(plan.totals.stays)} of open orders that do not move.</li>}
        </ul>
      </>}
      <h3>Deal by deal</h3>
      <div className="scroll">
        <table className="cards">
          <thead>
            <tr><th>Deal</th><th className="n">Left to spend, old records</th><th className="n">In the test load</th><th className="n">Difference</th>
              <th className="n">Open orders that should move</th><th className="n">In the test load</th><th className="n">Difference</th><th>Result</th></tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td>{r.title}<small>{r.id}</small></td>
                <td className="n" data-label="Left, old records">{money(r.room)}</td><td className="n" data-label="Left, test load">{money(r.podRoom)}</td><td className="n" data-label="Difference">{gap(r.room, r.podRoom)}</td>
                <td className="n" data-label="Orders to move">{money(r.open)}</td><td className="n" data-label="Orders, test load">{money(r.podOpen)}</td><td className="n" data-label="Difference">{gap(r.open, r.podOpen)}</td>
                <td data-label="Result"><span className={`state ${r.result}`}>{RESULT[r.result]}</span>{r.missing.length > 0 && <small>{r.missing.join(", ")}</small>}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr><th>Total</th><td className="n" data-label="Left, old records">{money(t.room)}</td><td className="n" data-label="Left, test load">{money(t.podRoom)}</td><td className="n" data-label="Difference">{gap(t.room, t.podRoom)}</td>
              <td className="n" data-label="Orders to move">{money(t.open)}</td><td className="n" data-label="Orders, test load">{money(t.podOpen)}</td><td className="n" data-label="Difference">{gap(t.open, t.podOpen)}</td><td /></tr>
          </tfoot>
        </table>
      </div>
      <p className="hint">The old-record columns are worked out from the extracts and your decisions, not from the load files. A mistake in a file shows here as a difference. A wrong decision does not.</p>
    </section>
  );
}
