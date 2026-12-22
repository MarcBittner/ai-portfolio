import { useCallback, useEffect, useState } from 'react';
import { api } from './api';
import Builder from './Builder';
import Reconcile from './Reconcile';
import RunLog from './RunLog';
import Scale from './Scale';
import type { State } from './types';

type Tab = 'builder' | 'runlog' | 'scale' | 'reconcile';
const TABS: { id: Tab; label: string }[] = [
  { id: 'builder', label: '1. Rule builder' },
  { id: 'runlog', label: '2. Run log and chaos' },
  { id: 'scale', label: '3. Many customers' },
  { id: 'reconcile', label: '4. Reconcile and backtest' },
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
        <p className="sub">Trading rules that place each order exactly once, for one customer or thousands, and a ledger that matches the exchange.</p>
        <div className="chips">
          <span className="chip">React</span>
          <span className="chip">Node + Express REST API</span>
          <span className="chip">MongoDB</span>
          <span className="chip">Paper trading</span>
        </div>
        <p className="notice" data-t="disclaimer">
          All data is invented: two made-up assets, a simulated exchange, no real money and no real customers. Not investment advice. No AI model is called.
        </p>
      </header>

      <section className="try" data-t="try-this">
        <h2>Try this (about 3 minutes)</h2>
        <ol>
          <li><b>Rule builder:</b> pick the template <i>Dip buy, only when oversold</i> and press <b>Save rule</b>.</li>
          <li><b>Run log:</b> press <b>Fire with exchange timeout</b>, then <b>Duplicate trigger</b>. One order, retried with the same key.</li>
          <li><b>Many customers:</b> press <b>Run one trigger for every customer</b>.</li>
          <li><b>Run log:</b> press <b>Fire with late fill</b>. Then on <b>Reconcile and backtest</b> press <b>Repair with adjusting entry</b>.</li>
          <li>On the same screen press <b>Run backtest</b>.</li>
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
      {state && tab === 'scale' && <Scale state={state} act={act} busy={busy} />}
      {state && tab === 'reconcile' && <Reconcile state={state} act={act} busy={busy} />}

      <footer>
        <p>All prices, orders and balances are synthetic and are reset for each visitor session.</p>
      </footer>
    </div>
  );
}
