import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import type { Board, Fault, Order, Quote } from '../src/types';
import './style.css';

const money = (cents: number) => `RM ${(cents / 100).toLocaleString('en-MY', { minimumFractionDigits: 2 })}`;

const STATUS: Record<Order['status'], string> = {
  QUOTED: 'Quoted',
  ID_REVIEW: 'ID under review',
  ID_CHECKED: 'ID checked',
  PAID: 'Paid, not covered',
  COVERED: 'Covered',
  REFUNDED: 'Refunded',
};

const FAULTS: [Fault, string][] = [
  ['none', 'Nothing goes wrong'],
  ['webhook_twice', 'Payment notice arrives twice'],
  ['webhook_lost', 'Payment notice is lost'],
  ['insurer_timeout', 'Insurer times out'],
  ['insurer_down', 'Insurer is down'],
];

async function api<T>(path: string, body?: object): Promise<T> {
  const res = await fetch(path, body && { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  const out = await res.json();
  if (!res.ok) throw new Error(out.error);
  return out;
}

function App() {
  const [board, setBoard] = useState<Board>();
  const [selected, setSelected] = useState('seed-stuck-0003');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => setBoard(await api<Board>('/api/board')), []);
  const run = useCallback(
    async (work: () => Promise<unknown>) => {
      setBusy(true);
      setError('');
      try {
        await work();
      } catch (e) {
        setError((e as Error).message);
      }
      await load().catch((e: Error) => setError(e.message));
      setBusy(false);
    },
    [load],
  );
  useEffect(() => {
    void run(async () => undefined);
  }, [run]);

  const order = board?.orders.find((o) => o.id === selected);

  return (
    <main>
      <header>
        <h1>Motor cover checkout</h1>
        <p>Buy car insurance, then break the payment or the insurer. No buyer should pay and be left without cover.</p>
        <span className="note">All names, insurers and money are invented.</span>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {board && (
        <section className={board.paidNotCovered ? 'banner bad' : 'banner good'}>
          <div>
            <strong>{board.paidNotCovered}</strong> paid without confirmed cover
          </div>
          <ul>
            {board.checks.slice(1).map((c) => (
              <li key={c.name}>
                <b>{c.broken}</b> {c.name.toLowerCase()}
              </li>
            ))}
          </ul>
          <button disabled={busy} onClick={() => run(() => api('/api/recover', {}))}>Run recovery</button>
          <button className="quiet" disabled={busy} onClick={() => run(async () => { await api('/api/reset', {}); setSelected('seed-stuck-0003'); })}>
            Reset sample data
          </button>
        </section>
      )}
      <div className="columns">
        <NewOrder busy={busy} run={run} onCreated={setSelected} />
        <section className="card">
          <h2>Orders</h2>
          <table>
            <thead>
              <tr><th>Driver</th><th>Plate</th><th>Premium</th><th>Status</th></tr>
            </thead>
            <tbody>
              {board?.orders.map((o) => (
                <tr key={o.id} className={o.id === selected ? 'selected' : ''}>
                  <td><button className="link" onClick={() => setSelected(o.id)}>{o.buyer}</button></td>
                  <td>{o.plate}</td>
                  <td>{money(o.premiumCents)}</td>
                  <td><span className={`tag ${o.status}`}>{STATUS[o.status]}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        {order && <Detail order={order} busy={busy} run={run} />}
      </div>
    </main>
  );
}

type Run = (work: () => Promise<unknown>) => Promise<void>;

function NewOrder({ busy, run, onCreated }: { busy: boolean; run: Run; onCreated: (id: string) => void }) {
  const [buyer, setBuyer] = useState('Farah Iskandar');
  const [plate, setPlate] = useState('VBN 3318');
  const [carValue, setCarValue] = useState('55000');
  const [claimFreeYears, setYears] = useState('2');
  const [list, setList] = useState<Quote[]>([]);

  const getQuotes = (e: FormEvent) => {
    e.preventDefault();
    void run(async () => setList(await api<Quote[]>(`/api/quotes?carValue=${encodeURIComponent(carValue)}&claimFreeYears=${claimFreeYears}`)));
  };
  const choose = (insurer: string) =>
    run(async () => {
      const id = `ord-${crypto.randomUUID().slice(0, 13)}`;
      await api('/api/orders', { id, buyer, plate, carValue: Number(carValue), claimFreeYears: Number(claimFreeYears), insurer });
      setList([]);
      onCreated(id);
    });
  const change = (set: (v: string) => void) => (e: { target: { value: string } }) => {
    set(e.target.value);
    setList([]);
  };

  return (
    <section className="card">
      <h2>New buyer</h2>
      <form onSubmit={getQuotes}>
        <label>Driver name<input value={buyer} onChange={change(setBuyer)} /></label>
        <label>Plate<input value={plate} onChange={change(setPlate)} /></label>
        <label>Car value (RM)<input inputMode="numeric" value={carValue} onChange={change(setCarValue)} /></label>
        <label>Claim-free years
          <select value={claimFreeYears} onChange={change(setYears)}>
            {[0, 1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}
          </select>
        </label>
        <button disabled={busy}>Get quotes</button>
      </form>
      <ul className="quotes">
        {list.map((q) => (
          <li key={q.insurer}>
            <span><b>{q.insurer}</b><br />{q.kind}</span>
            <span>{money(q.premiumCents)}</span>
            <button disabled={busy} onClick={() => choose(q.insurer)} aria-label={`Choose ${q.insurer}`}>Choose</button>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Detail({ order, busy, run }: { order: Order; busy: boolean; run: Run }) {
  const [idNumber, setIdNumber] = useState('880214-14-5521');
  const [fault, setFault] = useState<Fault>('none');
  const act = (action: string, body: object = {}) => run(() => api(`/api/orders/${order.id}/${action}`, body));

  return (
    <section className="card detail">
      <h2>{order.buyer}, {order.plate}</h2>
      <p>
        {order.insurer}, {order.kind.toLowerCase()}, {money(order.premiumCents)}. <span className={`tag ${order.status}`}>{STATUS[order.status]}</span>
      </p>
      <dl>
        <dt>ID</dt><dd>{order.idLast4 ? `ending ${order.idLast4}` : 'not given'}</dd>
        <dt>Charged</dt><dd>{money(order.chargedCents)}</dd>
        <dt>Refunded</dt><dd>{money(order.refundedCents)}</dd>
        <dt>Policy</dt><dd>{order.policyNo ?? 'none'}</dd>
      </dl>
      {order.status === 'QUOTED' && (
        <div className="step">
          <label>ID number<input value={idNumber} onChange={(e) => setIdNumber(e.target.value)} /></label>
          <button disabled={busy} onClick={() => act('identity', { idNumber })}>Check identity</button>
          <small>An ID ending 0000 goes to manual review.</small>
        </div>
      )}
      {order.status === 'ID_REVIEW' && (
        <div className="step">
          <button disabled={busy} onClick={() => act('approve')}>Approve identity</button>
        </div>
      )}
      {order.status === 'ID_CHECKED' && (
        <div className="step">
          <label>What goes wrong
            <select value={fault} onChange={(e) => setFault(e.target.value as Fault)}>
              {FAULTS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <button disabled={busy} onClick={() => act('pay', { fault })}>Pay {money(order.premiumCents)}</button>
        </div>
      )}
      <h3>What happened</h3>
      <ol className="trace">
        {order.events.map((e, i) => (
          <li key={i}>
            <span className="actor">{e.actor}</span>
            <span>{e.message}</span>
            <code title="Request id, also in the server log">{e.requestId}</code>
          </li>
        ))}
      </ol>
    </section>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
