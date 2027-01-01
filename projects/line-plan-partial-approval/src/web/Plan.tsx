import type { ItemView, State } from '../core/view';
import type { Send } from './App';

export function Plan({ state, busy, send }: { state: State; busy: boolean; send: Send }) {
  const edit = (i: ItemView, field: 'price' | 'fabric' | 'month', value: string) =>
    send('/api/edit', { item: i.n, field, value: field === 'fabric' ? value : Number(value), version: i.version });
  return (
    <details className="plan">
      <summary>The whole plan, 24 items (you can change it by hand here)</summary>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Item</th>
              <th>Price</th>
              <th>Cost</th>
              <th>Fabric</th>
              <th>Delivery</th>
              <th>Pieces</th>
            </tr>
          </thead>
          <tbody>
            {state.items.map((i) => (
              <tr key={i.n}>
                <th>
                  {i.n}. {i.name} <small>{i.group}</small>
                  {i.locked && <small className="locked">Already ordered from the factory: locked</small>}
                  {i.note && <small>{i.note}</small>}
                </th>
                <td>
                  <select aria-label={`Price of item ${i.n}`} value={i.price} disabled={busy || i.locked} onChange={(e) => void edit(i, 'price', e.target.value)}>
                    {state.priceSteps.map((p) => (
                      <option key={p} value={p}>
                        ${p}
                      </option>
                    ))}
                  </select>
                </td>
                <td>${i.cost.toFixed(2)}</td>
                <td>
                  <select aria-label={`Fabric of item ${i.n}`} value={i.fabric} disabled={busy || i.locked} onChange={(e) => void edit(i, 'fabric', e.target.value)}>
                    {i.fabricChoices.map((f) => (
                      <option key={f}>{f}</option>
                    ))}
                  </select>
                </td>
                <td>
                  <select aria-label={`Delivery month of item ${i.n}`} value={i.month} disabled={busy || i.locked} onChange={(e) => void edit(i, 'month', e.target.value)}>
                    {state.months.map((m, k) => (
                      <option key={m} value={k}>
                        {m}
                      </option>
                    ))}
                  </select>
                </td>
                <td>{i.pieces.toLocaleString('en-US')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
