import type { Meta, View } from "../server/view";
import type { Send } from "./App";
import { money, yards } from "./format";

export function Plan({ view, meta, send }: { view: View; meta: Meta; send: Send }) {
  const months = Object.entries(meta.months);
  return (
    <section id="plan">
      <details>
        <summary>The line plan: all 24 items, and change one by hand</summary>
        <p>
          A change made here is yours, not the assistant's. The same limits apply, and an undo keeps it.
          Items already ordered from the factory are locked.
        </p>
        <div className="scroll">
          <table>
            <thead><tr><th>Item</th><th>Price</th><th>Cost</th><th>Fabric</th><th>Delivery</th><th>Planned pieces</th></tr></thead>
            <tbody>
              {view.items.map((i) => {
                const edit = (field: string, to: string | number) =>
                  send("/api/edit", { itemId: i.id, field, to, version: i.version });
                return (
                  <tr key={i.id}>
                    <th scope="row">
                      {i.id}. {i.name}<small>{i.group}{i.locked ? " · ordered, locked" : ""}</small>
                      {i.supplierNote && <small className="note">Note on the item: “{i.supplierNote}” It is only text.</small>}
                    </th>
                    <td>
                      <select aria-label={`Price of item ${i.id}`} value={i.price} disabled={i.locked} onChange={(e) => edit("price", Number(e.target.value))}>
                        {meta.priceSteps.map((p) => <option key={p} value={p}>${p}</option>)}
                      </select>
                    </td>
                    <td>{money(i.cost)}</td>
                    <td>
                      <select aria-label={`Fabric of item ${i.id}`} value={i.fabric} disabled={i.locked} onChange={(e) => edit("fabric", e.target.value)}>
                        {meta.fabrics.filter((f) => f.groups.includes(i.group)).map((f) => (
                          <option key={f.name} value={f.name}>{f.name} (from {f.arrives})</option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <select aria-label={`Delivery month of item ${i.id}`} value={i.month} disabled={i.locked} onChange={(e) => edit("month", Number(e.target.value))}>
                        {months.map(([n, name]) => <option key={n} value={n}>{name}</option>)}
                      </select>
                    </td>
                    <td>{yards(i.pieces)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
