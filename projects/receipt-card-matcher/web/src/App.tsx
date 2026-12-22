import { useCallback, useEffect, useState } from 'react';
import { money, statusLabel, summary, type Charge, type Receipt, type State } from './model';

type Reply = { message?: string; error?: string; accepted?: boolean; csv?: string; count?: number; id?: number };

async function call(path: string, body?: object): Promise<Reply & Partial<State>> {
  const res = await fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined);
  return res.json();
}

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [selected, setSelected] = useState(4);
  const [notice, setNotice] = useState<{ text: string; bad: boolean } | null>(null);
  const [busy, setBusy] = useState('');
  const [feed, setFeed] = useState('');
  const [scan, setScan] = useState('');
  const [csv, setCsv] = useState('');

  const load = useCallback(async () => {
    const s = (await call('/api/state')) as State;
    setState(s);
    setFeed((f) => f || s.sampleFeed);
  }, []);
  useEffect(() => { load().catch(() => setNotice({ text: 'Could not load. Reload the page.', bad: true })); }, [load]);

  async function act(path: string, body: object = {}, label = 'Working'): Promise<Reply | null> {
    setBusy(label);
    setNotice(null);
    try {
      const reply = await call(path, body);
      setNotice({ text: reply.error ?? reply.message ?? '', bad: !!reply.error || reply.accepted === false });
      await load();
      return reply.error ? null : reply;
    } catch {
      setNotice({ text: 'The request failed. Try again.', bad: true });
      return null;
    } finally {
      setBusy('');
    }
  }

  if (!state) return <main><p>{notice?.text ?? 'Loading…'}</p></main>;
  const totals = summary(state);
  const receipt = state.receipts.find((r) => r.id === selected) ?? state.receipts[0];

  return (
    <main>
      <header>
        <div>
          <h1>Match receipts to card charges</h1>
          <p>Imported card transactions on one side, scanned receipts on the other. Only proven matches go through on their own. Sample data is invented.</p>
        </div>
        <button className="quiet" onClick={() => { setCsv(''); setSelected(4); act('/api/reset'); }}>Reset sample data</button>
      </header>

      <ul className="totals">
        <li><strong>{totals.matched}</strong> matched</li>
        <li className="warn"><strong>{totals.review}</strong> need you</li>
        <li><strong>{totals.missing}</strong> charges with no receipt</li>
        <li><strong>{totals.toExport}</strong> ready for accounting</li>
      </ul>

      <p className={`notice ${notice?.bad ? 'bad' : ''}`} role="status">{busy ? `${busy}…` : notice?.text}</p>

      <div className="columns">
        <section>
          <h2>Receipts</h2>
          <ul className="list">
            {state.receipts.map((r) => (
              <li key={r.id}>
                <button className={r.id === receipt?.id ? 'row on' : 'row'} onClick={() => { setSelected(r.id); setNotice(null); }}>
                  <span><b>R{r.id}</b> {r.merchant} <small>{money(r.total, r.currency)}</small></span>
                  <span className={`badge ${r.status}`}>{statusLabel[r.status]}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
        {receipt && <Detail key={receipt.id} receipt={receipt} charges={state.charges} busy={!!busy} act={act} />}
      </div>

      <section>
        <h2>Card charges</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Transaction</th><th>Date</th><th>Merchant</th><th>Cardholder</th><th className="num">Amount</th><th>Account</th><th>Receipt</th></tr></thead>
            <tbody>
              {state.charges.map((c) => (
                <tr key={c.id}>
                  <td>{c.id}</td><td>{c.date}</td><td>{c.merchant}</td><td>{c.cardholder}</td>
                  <td className="num">{money(c.amount, c.currency)}</td><td>{c.account}</td>
                  <td>{c.receipt_id ? `R${c.receipt_id}${c.exported ? ', exported' : ''}` : <em>missing</em>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <div className="columns">
        <section>
          <h2>Import card feed</h2>
          <p>Importing the same feed again adds nothing, so a retry is safe.</p>
          <textarea aria-label="Card feed CSV" rows={8} value={feed} onChange={(e) => setFeed(e.target.value)} />
          <button disabled={!!busy} onClick={() => act('/api/feed', { csv: feed })}>Import card feed</button>
        </section>
        <section>
          <h2>Scan a receipt</h2>
          <p>Paste the text a scanner would produce: merchant, date as YYYY-MM-DD, total line.</p>
          <textarea aria-label="Receipt text" rows={8} value={scan} placeholder={'Northline Air\n2026-03-07\nTOTAL 289.30'} onChange={(e) => setScan(e.target.value)} />
          <button disabled={!!busy || !scan.trim()} onClick={async () => { const r = await act('/api/receipts', { text: scan }); if (r?.id) { setSelected(r.id); setScan(''); } }}>Scan receipt</button>
        </section>
      </div>

      <section>
        <h2>Accounting export</h2>
        <p>Each charge with a receipt becomes a debit and a matching credit. A charge is exported once and then locked.</p>
        <button disabled={!!busy} onClick={async () => { const r = await act('/api/export'); if (r?.count) setCsv(r.csv ?? ''); }}>Export to accounting</button>
        {csv && (
          <>
            <pre className="scroll">{csv}</pre>
            <a download="journal.csv" href={`data:text/csv;charset=utf-8,${encodeURIComponent(csv)}`}>Download journal.csv</a>
          </>
        )}
      </section>
    </main>
  );
}

function Detail({ receipt, charges, busy, act }: { receipt: Receipt; charges: Charge[]; busy: boolean; act: (p: string, b?: object, l?: string) => Promise<Reply | null> }) {
  const open = charges.filter((c) => c.receipt_id === null);
  const [charge, setCharge] = useState(receipt.candidates.find((id) => open.some((c) => c.id === id)) ?? '');
  const [note, setNote] = useState('');
  const [wrong, setWrong] = useState(receipt.total === null ? '' : ((receipt.total + 3000) / 100).toFixed(2));
  const base = `/api/receipts/${receipt.id}`;
  const matched = charges.find((c) => c.id === receipt.charge_id);

  return (
    <section className="detail">
      <h2>Receipt R{receipt.id}</h2>
      <pre className="slip">{receipt.text}</pre>
      <p>Read by {receipt.read_by}: {receipt.merchant}, {receipt.date ?? 'no date'}, <b>{money(receipt.total, receipt.currency)}</b></p>
      <p className={receipt.status === 'review' ? 'why' : ''}>
        {matched && <>Charge {matched.id}, {matched.merchant}, {money(matched.amount, matched.currency)}. </>}
        {receipt.status === 'approved' || receipt.status === 'rejected' ? receipt.note : receipt.reason}
      </p>
      {!receipt.locked && (
        <>
          <button disabled={busy} onClick={() => act(`${base}/read-ai`, {}, 'Asking the model, up to 25 seconds')}>Read with AI</button>
          <div className="form">
            <label htmlFor="wrong">Test a wrong reading: total</label>
            <input id="wrong" inputMode="decimal" value={wrong} onChange={(e) => setWrong(e.target.value)} />
            <button className="quiet" disabled={busy} onClick={() => act(`${base}/test-reading`, { total: wrong })}>Check it</button>
          </div>
          {receipt.status === 'review' && (
            <div className="form">
              <label htmlFor="charge">Card charge</label>
              <select id="charge" value={charge} onChange={(e) => setCharge(e.target.value)}>
                <option value="">Choose a charge</option>
                {open.map((c) => <option key={c.id} value={c.id}>{c.id} {c.merchant} {money(c.amount, c.currency)}</option>)}
              </select>
              <label htmlFor="note">Why</label>
              <input id="note" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Tip written on the slip" />
              <button disabled={busy} onClick={() => act(`${base}/attach`, { charge_id: charge, note })}>Attach to charge</button>
              <button className="quiet" disabled={busy} onClick={() => act(`${base}/reject`, { note })}>Reject receipt</button>
            </div>
          )}
        </>
      )}
      {receipt.locked && <p>Already exported, so it is locked.</p>}
    </section>
  );
}
