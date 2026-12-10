import type { Flag, Row } from "@/lib/reconcile";
import { money, qty, rate, signed } from "./format";

const LABEL: Record<Flag, string> = { overrun: "Overrun", waiting: "Awaiting approval", near: "Near limit", ok: "On bid" };

export function BidTable({ rows }: { rows: Row[] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>Bid line</th>
            <th className="n">Bid</th>
            <th className="n">Approved</th>
            <th className="n">Installed</th>
            <th className="n">Over</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.code} data-code={r.code}>
              <td>
                {r.description}
                <small>
                  {r.code} · {rate(r.unitCents)} per {r.unit}
                </small>
              </td>
              <td className="n">{qty(r.bidQty)}</td>
              <td className="n">{r.approvedQty ? signed(r.approvedQty) : "–"}</td>
              <td className="n">{qty(r.installedQty)}</td>
              <td className="n">{r.overQty ? `${qty(r.overQty)} (${money(r.atRiskCents)})` : "–"}</td>
              <td>
                <span className={`flag ${r.flag}`}>{LABEL[r.flag]}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
