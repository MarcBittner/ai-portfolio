import { useState } from 'react';
import { api } from './api';
import type { Act } from './App';
import { LineChart } from './charts';
import type { BacktestOut, State } from './types';

export default function Reconcile({ state, act, busy }: { state: State; act: Act; busy: boolean }) {
  const [ruleId, setRuleId] = useState('r-dip');
  const [bt, setBt] = useState<BacktestOut | null>(null);
  const sel = state.rules.some((r) => r.id === ruleId) ? ruleId : (state.rules[0]?.id ?? '');
  const { accounts, unmatched } = state.reconcile;
  const money = (n: number) => n.toLocaleString('en-US', { maximumFractionDigits: 6 });

  return (
    <div data-t="reconcile">
      <h2>Reconcile and backtest</h2>
      <p className="hint">The platform ledger is append-only. A mismatch with the exchange is fixed by appending an adjusting entry, never by editing a row.</p>

      <div className="scroll">
      <table className="grid" data-t="balances">
        <thead><tr><th>Account</th><th>Platform ledger</th><th>Simulated exchange</th><th>Difference</th><th>Status</th></tr></thead>
        <tbody>
          {accounts.map((a) => (
            <tr key={a.account} data-account={a.account} data-status={a.status}>
              <td>{a.account}</td><td>{money(a.ledger)}</td><td>{money(a.exchange)}</td><td>{money(a.diff)}</td>
              <td><span className={`status ${a.status === 'match' ? 'filled' : 'dead_letter'}`}>{a.status}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>

      {unmatched.length === 0 ? (
        <p className="ok" data-t="all-match">Ledger and exchange match. Nothing to repair.</p>
      ) : (
        <div data-t="mismatches">
          <h3>Mismatches ({unmatched.length})</h3>
          {unmatched.map((u) => (
            <div className="mismatch" key={u.exchangeOrderId} data-mismatch={u.exchangeOrderId}>
              <div>
                <b>{u.orderId ?? 'unknown order'}</b> ({u.exchangeOrderId}): exchange filled {u.side} {u.qty} {u.asset} at {u.price}. {u.reason}
              </div>
              <button data-repair={u.exchangeOrderId} className="primary" disabled={busy || !u.orderId} onClick={() => void act(async () => { await api('POST', '/reconcile/repair', { orderId: u.orderId }); })}>
                Repair with adjusting entry
              </button>
            </div>
          ))}
        </div>
      )}

      <h3>Ledger (newest first, append-only)</h3>
      <div className="scroll">
      <table className="grid" data-t="ledger">
        <thead><tr><th>#</th><th>Kind</th><th>Account</th><th>Change</th><th>Order</th><th>Note</th><th>Row hash</th></tr></thead>
        <tbody>
          {state.ledger.map((e) => (
            <tr key={e.entryId} data-kind={e.kind}>
              <td>{e.seq}</td><td>{e.kind}</td><td>{e.account}</td><td>{money(e.delta)}</td><td>{e.orderId ?? ''}</td><td>{e.note}</td><td><code>{e.hash.slice(0, 8)}</code></td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>

      <h3>Backtest against buy-and-hold</h3>
      <div className="panel">
        <div className="inline">
          <label className="inline">Rule
            <select id="bt-rule" value={sel} onChange={(e) => setRuleId(e.target.value)}>
              {state.rules.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </select>
          </label>
          <button id="bt-run" className="primary" disabled={busy || !sel} onClick={() => void act(async () => { setBt(await api<BacktestOut>('POST', '/backtest', { ruleId: sel })); })}>Run backtest</button>
        </div>
        {bt && (
          <div data-bt-result>
            <p className="hint">{bt.startNote}</p>
            <LineChart
              label={`Backtest of ${bt.ruleName} against buy-and-hold on synthetic ${bt.asset} candles`}
              lines={[
                { name: 'buy-and-hold', color: '#94a3b8', values: bt.series.map((s) => s.hold) },
                { name: bt.ruleName, color: '#2dd4bf', values: bt.series.map((s) => s.rule) },
              ]}
            />
            <p className="legend"><span className="sw hold" /> buy-and-hold <span className="sw rule" /> {bt.ruleName}</p>
            <p data-t="bt-summary">
              Rule: {bt.summary.ruleFinal.toLocaleString('en-US')} PUSD ({bt.summary.rulePct}%) after {bt.summary.trades} trades. Buy-and-hold: {bt.summary.holdFinal.toLocaleString('en-US')} PUSD ({bt.summary.holdPct}%). Synthetic candles, not a forecast.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
