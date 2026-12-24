import Ruling from "./Ruling";
import type { Result } from "./types";
import { money } from "./view";

interface Props { result: Result; accept: (id: string, note: string) => void; withdraw: (id: string) => void }

export default function InvoiceTab({ result, accept, withdraw }: Props) {
  const { invoice, decision } = result;
  return (
    <section>
      <h3>{invoice.lines} lines billed, {invoice.findings.length} do not match the contract or your own lists</h3>
      {invoice.findings.length > 0 && (
        <div className="scroll">
          <table className="cards">
            <thead><tr><th>Line</th><th>Item</th><th className="num">Billed</th><th className="num">Not owed</th><th>Why</th><th>Decision</th></tr></thead>
            <tbody>
              {invoice.findings.map((f) => (
                <tr key={f.id}>
                  <td data-name="Line">{f.line}</td><td>{f.item}</td><td className="num" data-name="Billed">{money(f.billed)}</td>
                  <td className="num" data-name="Not owed">{f.accepted ? money(0) : money(f.amount)}</td>
                  <td>{f.text} <span className="muted">{f.clause}.</span></td>
                  <td><Ruling point={f} accept={accept} withdraw={withdraw} button="Accept this line" hint="What the provider sent" /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="scroll">
        <table className="totals"><tbody>
          <tr><td>Invoiced</td><td className="num">{money(invoice.invoiced)}</td></tr>
          <tr><td>Overbilled</td><td className="num">-{money(invoice.overbilled)}</td></tr>
          <tr><td>Service credit, {decision.credit_percent}% of {money(invoice.recurring)} recurring fees</td><td className="num">-{money(decision.credit)}</td></tr>
          {decision.claim_later > 0 && <tr><td>Dispute period over: pay in full, claim on the next invoice</td><td className="num">+{money(decision.claim_later)}</td></tr>}
          <tr><th>Pay now</th><th className="num">{money(decision.pay_now)}</th></tr>
        </tbody></table>
      </div>
      {invoice.uncovered.length > 0 && (
        <>
          <h3>In use, but not on the invoice</h3>
          <p>You pay nothing for these, but the provider may not know them. Then they get no patches and no help desk. Ask for them to be added.</p>
          <ul>{invoice.uncovered.map((u) => <li key={u.kind + u.id}>{u.id} ({u.note ? `${u.kind}, ${u.note}` : u.kind})</li>)}</ul>
        </>
      )}
    </section>
  );
}
