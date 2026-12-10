import type { Order, Row } from "@/lib/reconcile";
import { price } from "@/lib/reconcile";
import { money, signed } from "./format";

type Props = {
  orders: (Order & { id: number })[];
  rows: Row[];
  onDecide: (id: number, decision: "approved" | "rejected", reason?: string) => void;
};

export function OrderList({ orders, rows, onDecide }: Props) {
  return (
    <section>
      <h2>2. Approve change orders</h2>
      <ul className="orders">
        {orders.map((o) => {
          const line = rows.find((r) => r.code === o.code);
          return (
            <li key={o.id}>
              <div>
                <strong>
                  CO-{o.id} · {line?.description} {signed(o.quantity)} {line?.unit} ·{" "}
                  {money(price(o.quantity, line?.unitCents ?? 0))}
                </strong>
                <small>“{o.note}”</small>
                {o.reason && <small>Reason: {o.reason}</small>}
              </div>
              {o.status === "pending" ? (
                <span className="actions">
                  <button className="primary" onClick={() => onDecide(o.id, "approved")}>
                    Approve
                  </button>
                  <button
                    onClick={() => {
                      const reason = window.prompt("Why reject it?");
                      if (reason !== null) onDecide(o.id, "rejected", reason);
                    }}
                  >
                    Reject
                  </button>
                </span>
              ) : (
                <span className={`flag ${o.status === "approved" ? "ok" : "overrun"}`}>{o.status}</span>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
