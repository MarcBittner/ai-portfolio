import { useState } from 'react';
import { api } from './api';
import type { Act } from './App';
import type { State } from './types';

type Result = { ruleName: string; candle: number; customers: number; deliveries: number; stored: number; refused: number; workers: { A: number; B: number }; ms: number };

export default function Scale({ state, act, busy }: { state: State; act: Act; busy: boolean }) {
  const [ruleId, setRuleId] = useState('r-dip');
  const [customers, setCustomers] = useState(2000);
  const [out, setOut] = useState<Result | null>(null);
  const sel = state.rules.some((r) => r.id === ruleId) ? ruleId : (state.rules[0]?.id ?? '');

  return (
    <div data-t="scale">
      <h2>One market move, many customers</h2>
      <p className="hint">Every customer runs the same rule and it triggers on the current candle. Two workers receive that trigger at once and both write every order to MongoDB. A unique index on the idempotency key lets each order in once. This writes order intents only; nothing is sent to the simulated exchange.</p>
      <div className="panel">
        <div className="inline">
          <label className="inline">Rule
            <select id="sc-rule" value={sel} onChange={(e) => setRuleId(e.target.value)}>
              {state.rules.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </select>
          </label>
          <label className="inline">Customers
            <select id="sc-customers" value={customers} onChange={(e) => setCustomers(Number(e.target.value))}>
              <option value={100}>100</option>
              <option value={500}>500</option>
              <option value={2000}>2000</option>
            </select>
          </label>
          <button id="sc-run" className="primary" disabled={busy || !sel} onClick={() => void act(async () => { setOut(await api<Result>('POST', '/scale', { ruleId: sel, customers })); })}>Run one trigger for every customer</button>
        </div>
        {out && (
          <dl className="stats" data-t="scale-result">
            <div><dt>Deliveries received</dt><dd data-t="sc-deliveries">{out.deliveries}</dd></div>
            <div><dt>Orders stored</dt><dd data-t="sc-stored">{out.stored}</dd></div>
            <div><dt>Duplicates refused</dt><dd data-t="sc-refused">{out.refused}</dd></div>
            <div><dt>Written by worker A / B</dt><dd>{out.workers.A} / {out.workers.B}</dd></div>
            <div><dt>Time</dt><dd>{out.ms} ms</dd></div>
          </dl>
        )}
      </div>
    </div>
  );
}
