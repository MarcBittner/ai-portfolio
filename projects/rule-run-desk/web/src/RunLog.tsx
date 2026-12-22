import { useState } from 'react';
import { api } from './api';
import type { Act } from './App';
import { LineChart, usePrices } from './charts';
import type { AssetId, OrderRow, State } from './types';

const STATUS_LABEL: Record<string, string> = {
  pending: 'pending',
  submitted: 'submitted, fill not received',
  filled: 'filled',
  dead_letter: 'dead-letter',
};

export default function RunLog({ state, act, busy }: { state: State; act: Act; busy: boolean }) {
  const [ruleId, setRuleId] = useState('r-dca');
  const [asset, setAsset] = useState<AssetId>('NMB');
  const prices = usePrices(asset);
  const sel = state.rules.some((r) => r.id === ruleId) ? ruleId : (state.rules[0]?.id ?? '');
  const cursor = state.session.cursor;
  const fire = (mode?: string) => act(async () => { await api('POST', `/rules/${sel}/fire`, mode ? { mode } : {}); });

  return (
    <div data-t="runlog">
      <h2>Run log with chaos controls</h2>
      <p className="hint">A seeded price feed triggers rules. Each firing becomes an order intent with an idempotency key, sent to a simulated exchange. Scheduled faults (orders 2, 4, 6 and 8 of a session) are fixed so the path repeats.</p>

      <div className="panel">
        <div className="inline">
          <b>Feed: candle {cursor} of {state.session.total - 1}</b>
          <button id="b-step1" disabled={busy} onClick={() => void act(async () => { await api('POST', '/feed/step', { n: 1 }); })}>Step 1</button>
          <button id="b-step12" disabled={busy} onClick={() => void act(async () => { await api('POST', '/feed/step', { n: 12 }); })}>Step 12</button>
          <button id="b-step48" disabled={busy} onClick={() => void act(async () => { await api('POST', '/feed/step', { n: 48 }); })}>Step 48</button>
          <label className="inline">Chart
            <select value={asset} onChange={(e) => setAsset(e.target.value as AssetId)} aria-label="chart asset">
              <option value="NMB">NMB (synthetic)</option>
              <option value="QTZ">QTZ (synthetic)</option>
            </select>
          </label>
        </div>
        <LineChart
          label={`Synthetic ${asset} price up to candle ${cursor}`}
          cursor={cursor}
          lines={[
            { name: 'full', color: '#475569', values: prices },
            { name: 'revealed', color: '#2dd4bf', values: prices.slice(0, cursor + 1) },
          ]}
          markers={state.orders.filter((o) => o.asset === asset).map((o) => ({ x: o.candleIndex, text: `${o.id} ${o.side}` }))}
        />
      </div>

      <div className="panel">
        <div className="inline">
          <label className="inline">Rule
            <select id="sel-rule" value={sel} onChange={(e) => setRuleId(e.target.value)}>
              {state.rules.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </select>
          </label>
          <button id="b-fire" className="primary" disabled={busy || !sel} onClick={() => void fire()}>Fire now</button>
          <button id="b-timeout" disabled={busy || !sel} onClick={() => void fire('timeout')}>Fire with exchange timeout</button>
          <button id="b-late" disabled={busy || !sel} onClick={() => void fire('late')}>Fire with late fill</button>
          <button id="b-reject" disabled={busy || !sel} onClick={() => void fire('reject')}>Fire with reject</button>
          <button id="b-double" disabled={busy || !sel} onClick={() => void fire('double')}>Fire with double reply</button>
          <button id="b-dup" disabled={busy || !state.orders.length} onClick={() => void act(async () => { await api('POST', '/triggers/replay'); })}>Duplicate trigger</button>
        </div>
      </div>

      <h3>Orders ({state.orders.length})</h3>
      {state.orders.length === 0 ? <p className="hint" data-t="no-orders">No orders yet. Fire a rule, or step the feed.</p> : (
        <div className="scroll">
        <table className="grid" data-t="orders">
          <thead>
            <tr><th>Order</th><th>Rule and trigger</th><th>Trade</th><th>Idempotency key</th><th>Status</th><th>Attempts</th><th /></tr>
          </thead>
          <tbody>
            {state.orders.map((o) => <OrderRowView key={o.id} o={o} busy={busy} act={act} />)}
          </tbody>
        </table>
        </div>
      )}

      <h3>Event log</h3>
      <ul className="log" data-t="log">
        {state.log.map((l) => <li key={l.seq} className={l.level}><span className="ts">{l.ts.slice(11, 19)}</span> {l.msg}</li>)}
      </ul>
    </div>
  );
}

function OrderRowView({ o, busy, act }: { o: OrderRow; busy: boolean; act: Act }) {
  return (
    <tr data-order={o.id} data-status={o.status}>
      <td>{o.id}</td>
      <td>{o.ruleName}<br /><span className="hint">{o.reason}</span>{o.scheduled && <><br /><span className="tag">scheduled fault: {o.mode}</span></>}</td>
      <td>{o.side} {o.qty} {o.asset} at {o.price}</td>
      <td><code>{o.key}</code></td>
      <td><span className={`status ${o.status}`}>{STATUS_LABEL[o.status] ?? o.status}</span>{o.deadLetterReason && <><br /><span className="hint">{o.deadLetterReason}</span></>}{o.reconciled && <><br /><span className="hint">reconciled by adjusting entry</span></>}</td>
      <td>
        <ol className="attempts">
          {o.attempts.map((a) => (
            <li key={a.n}>#{a.n} {a.outcome}{a.backoffMs ? `, backoff ${a.backoffMs} ms` : ''}: {a.note}</li>
          ))}
        </ol>
      </td>
      <td className="row-actions">
        {o.status === 'dead_letter' && <button data-order-repair={o.id} disabled={busy} onClick={() => void act(async () => { await api('POST', `/orders/${o.id}/repair`); })}>Repair (re-send once)</button>}
        {o.status === 'submitted' && <button data-deliver={o.id} disabled={busy} onClick={() => void act(async () => { await api('POST', `/orders/${o.id}/deliver-fill`); })}>Deliver late fill report</button>}
      </td>
    </tr>
  );
}
