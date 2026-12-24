import { useState } from "react";
import { type Cell, type DeskState, type OrderView, type System, SYSTEMS } from "../shared/types";
import type { Act } from "./App";
import type { Answer } from "./api";

const TITLE: Record<System, [string, string]> = {
  payments: ["Payments", "Card processor"], crm: ["CRM", "Customer list"], email: ["Email", "Receipts and news"], warehouse: ["Warehouse", "Statistics"],
};
const TURN: Record<System, [string, string]> = {
  payments: ["Hold back confirmations", "Let confirmations through"], crm: ["Take the CRM down", "Bring the CRM back"],
  email: ["Take email down", "Bring email back"], warehouse: ["Take the warehouse down", "Bring the warehouse back"],
};
const MARK: Record<Cell, [string, string]> = { done: ["✓", "done"], waiting: ["…", "waiting"], none: ["", "nothing to do"] };

export function SystemCards({ d, act }: { d: DeskState; act: Act }) {
  const paid = d.idea.settings.charge !== "none";
  return (
    <div className="systems">
      {SYSTEMS.filter((s) => paid || s !== "payments").map((s) => {
        const x = d.systems[s];
        const last = x.latest[0];
        return (
          <article key={s} className={x.down ? "down" : ""}>
            <h3>{TITLE[s][0]}</h3>
            <p className="fine">{TITLE[s][1]}</p>
            <p className="count"><b>{x.count}</b> {x.count === 1 ? "record" : "records"}</p>
            <p className={x.waiting ? "bad" : "fine"} aria-live="polite">
              {x.waiting ? `${x.waiting} waiting${x.tries ? `, asked ${x.tries} ${x.tries === 1 ? "time" : "times"}` : ""}` : x.down ? "Down, nothing waiting" : "Up to date"}
            </p>
            {d.idea.state !== "closed" && <button className="quiet" aria-pressed={x.down} onClick={() => act("switch", { system: s, down: !x.down })}>{TURN[s][x.down ? 1 : 0]}</button>}
            {last && (
              <dl aria-label={`The last record in ${TITLE[s][0]}`}>
                {Object.entries(last).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{k === "amount" ? (Number(v) / 100).toFixed(2) : Array.isArray(v) ? v.join(", ") || "none" : v === "" ? "none" : String(v)}</dd></div>)}
              </dl>
            )}
          </article>
        );
      })}
    </div>
  );
}

export function Orders({ d, children }: { d: Answer; children?: (o: OrderView) => React.ReactNode }) {
  const [all, setAll] = useState(false);
  const paid = d.idea.settings.charge !== "none";
  const cols = SYSTEMS.filter((s) => paid || s !== "payments");
  const rank = (o: OrderView) => (o.state === "refund failed" ? 0 : Object.values(o.cells).includes("waiting") ? 1 : 2);
  const rows = [...d.orders].sort((a, b) => rank(a) - rank(b) || b.id - a.id);
  if (!rows.length) return <p className="fine">No orders yet. Send some buyers, or order on the page yourself.</p>;
  return (
    <>
      <div className="scroll">
        <table>
          <thead><tr><th>Person</th><th>Order</th>{cols.map((s) => <th key={s} className="c">{TITLE[s][0]}</th>)}</tr></thead>
          <tbody>
            {rows.slice(0, all ? 400 : 8).map((o) => (
              <tr key={o.id}>
                <td>{o.name ?? <i>{o.state === "declined" ? "not kept" : "erased"}</i>}{o.email && <small>{o.email}</small>}</td>
                <td>{o.state === "done" ? (paid ? "ordered" : "signed up") : o.state}{o.bonus && o.name && <small>with {d.idea.facts.bonus?.what}</small>}{o.reference && <small>paid back by hand: {o.reference}</small>}{children?.(o)}</td>
                {cols.map((s) => <td key={s} className={`c ${o.cells[s]}`}><span aria-label={MARK[o.cells[s]][1]}>{MARK[o.cells[s]][0]}</span></td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > 8 && <button className="quiet" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${rows.length}`}</button>}
    </>
  );
}
