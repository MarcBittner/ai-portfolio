import type { Money, Plan } from "./engine/plan";

/** Lets the reader add up the figures above by hand. */
export function Breakdown({ plan, money }: { plan: Plan; money: Money }) {
  const rows = plan.deals.filter((d) => d.limits > 0);
  const t = plan.totals;
  const signed = rows.reduce((n, d) => n + (d.signed ?? 0), 0);
  if (!rows.length) return null;
  const line = (values: number[]) => ["Signed contract", "Old agreements", "Open orders, in full", "Same money again", "Other orders placed", "Left to spend"]
    .map((label, i) => <td className="n" data-label={label} key={label}>{i > 1 && i < 5 && values[i] ? "− " : ""}{money(values[i])}</td>);
  return (
    <details>
      <summary>Show this sum deal by deal</summary>
      <div className="scroll">
        <table className="cards">
          <thead><tr><th>Deal</th><th className="n">Signed contract</th><th className="n">Old agreements</th><th className="n">Open orders, in full</th>
            <th className="n">Same money again</th><th className="n">Other orders placed</th><th className="n">Left to spend</th></tr></thead>
          <tbody>{rows.map((d) => (
            <tr key={d.id}><td>{d.title}<small>{d.id}</small></td>{line([d.signed ?? 0, d.oldLimit, d.ordersInFull, d.twice, d.spent, d.room])}</tr>
          ))}</tbody>
          <tfoot><tr><th>Total</th>{line([signed, t.limits - signed, t.ordersInFull, t.twice, t.spent, t.room])}</tr></tfoot>
        </table>
      </div>
      <p>Customer contracts, drafts, and deals that end before cutover are not part of this sum. Orders placed above the allowed amount are not counted.</p>
    </details>
  );
}
