import { useCallback, useEffect, useState } from 'react';
import { api } from './api';
import Builder from './Builder';
import Reconcile from './Reconcile';
import RunLog from './RunLog';
import type { State } from './types';

export const AFFILIATION = 'Independent portfolio demo built for Coinrule; not affiliated with Coinrule and not their product.';

type Tab = 'builder' | 'runlog' | 'reconcile';
const TABS: { id: Tab; label: string }[] = [
  { id: 'builder', label: '1. Rule builder' },
  { id: 'runlog', label: '2. Run log and chaos' },
  { id: 'reconcile', label: '3. Reconcile and backtest' },
];

export type Act = (fn: () => Promise<unknown>) => Promise<void>;

export default function App() {
  const [state, setState] = useState<State | null>(null);
  const [tab, setTab] = useState<Tab>('builder');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    setState(await api<State>('GET', '/state'));
  }, []);

  useEffect(() => {
    refresh().catch((e: Error) => setErr(e.message));
  }, [refresh]);

  const act: Act = useCallback(
    async (fn) => {
      setBusy(true);
      setErr('');
      try {
        await fn();
      } catch (e) {
        setErr((e as Error).message);
      }
      try {
        await refresh();
      } catch (e) {
        setErr((e as Error).message);
      } finally {
        setBusy(false);
      }
    },
    [refresh],
  );

  return (
    <div className="app">
      <header>
        <h1>Rule run desk</h1>
        <p className="sub">A rule fires once, an order is placed once, and the exchange matches the platform ledger.</p>
        <div className="chips">
          <span className="chip">Synthetic data</span>
          <span className="chip">Paper trading</span>
          <span className="chip">Rules engine (no model)</span>
        </div>
        <p className="notice" data-t="disclaimer">
          Paper trading only. Not investment advice. Every price, balance and order on this page is synthetic: two invented assets (Nimbus, Quartzel), an invented exchange simulator, no real funds, no real exchange, no customers.
        </p>
        <p className="notice ai" data-t="ai-note">
          Where AI is used: nowhere. No model is called on this page. Tested code decides when a rule fires, whether a trigger is a duplicate, when to retry and when to dead-letter, and what a reconcile repair writes.
        </p>
      </header>

      <section className="try" data-t="try-this">
        <h2>Try this (about 3 minutes)</h2>
        <ol>
          <li><b>Rule builder:</b> pick a template, set the threshold to 0 to see validation, set it back and Save rule.</li>
          <li><b>Run log:</b> press Fire now, then Duplicate trigger. Still one order, and the log says the same key came back.</li>
          <li>Press Fire with exchange timeout. One order, a timeout, a retry after 500 ms with the same key, then filled.</li>
          <li>Press Fire with late fill, then open <b>Reconcile and backtest</b>. The exchange filled it but the ledger did not hear. Press Repair: an adjusting entry is appended and no row is edited.</li>
          <li>Back in the run log, press Fire with reject: the order is dead-lettered. Press Repair to re-send it once.</li>
          <li>Back on Reconcile, run the backtest: the rule against buy-and-hold on the same synthetic candles.</li>
        </ol>
      </section>

      <nav className="tabs" role="tablist">
        {TABS.map((t) => (
          <button key={t.id} role="tab" aria-selected={tab === t.id} className={tab === t.id ? 'on' : ''} data-tab={t.id} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
        <button className="ghost" id="b-reset" disabled={busy} onClick={() => void act(async () => { await api('POST', '/reset'); })}>Reset session</button>
      </nav>

      {err && <div className="error" role="alert" data-t="error">{err}</div>}
      {!state && !err && <p>Loading seeded session...</p>}
      {state && tab === 'builder' && <Builder state={state} act={act} busy={busy} />}
      {state && tab === 'runlog' && <RunLog state={state} act={act} busy={busy} />}
      {state && tab === 'reconcile' && <Reconcile state={state} act={act} busy={busy} />}

      <footer>
        <p data-t="affiliation">{AFFILIATION}</p>
        <p>All prices, orders and balances are synthetic and are reset for each visitor session.</p>
      </footer>
    </div>
  );
}
