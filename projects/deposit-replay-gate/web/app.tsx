import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import type { Safeguards } from '../src/handler.ts';
import type { Result } from '../src/replay.ts';

const CHECKS: { key: keyof Safeguards; name: string; detail: string }[] = [
  { key: 'idempotentWrites', name: 'Apply each partner event once', detail: 'The duplicate check is part of the balance write.' },
  { key: 'holdEarlyReversals', name: 'Remember early reversals', detail: 'A reversal with no deposit yet is kept, not thrown away.' },
  { key: 'exactAmounts', name: 'Read amounts exactly', detail: 'Money becomes whole pence or cents without floating point.' },
  { key: 'atomicSpend', name: 'Check the balance while spending', detail: 'A card payment can only take money that is still there.' },
];
const NONE: Safeguards = { idempotentWrites: false, holdEarlyReversals: false, exactAmounts: false, atomicSpend: false };

type Replay = { results: Result[]; failed: number; ready: boolean };
type Run = { at: string; guard: Safeguards; failed: number; ready: boolean };

function App() {
  const [guard, setGuard] = useState<Safeguards>(NONE);
  const [out, setOut] = useState<Replay>();
  const [runs, setRuns] = useState<Run[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [forged, setForged] = useState('');

  const history = async () => setRuns(await (await fetch('/api/replays')).json());
  useEffect(() => { void history(); }, []);

  async function run() {
    setBusy(true);
    setError('');
    try {
      const res = await fetch('/api/replays', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(guard) });
      if (!res.ok) throw new Error();
      setOut(await res.json());
      await history();
    } catch {
      setError('The replay could not run. Try again.');
    }
    setBusy(false);
  }

  async function forge() {
    const res = await fetch('/v1/partner/events', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ id: 'evt_forged', type: 'deposit.settled', account: 'acct_ada', currency: 'USD', amount: '1000000.00', ref: 'dep_fake' }),
    });
    setForged(`${res.status} ${(await res.json()).error}: nothing was credited.`);
  }

  return (
    <main>
      <h1>Can this release move money safely?</h1>
      <p>Replay the banking partner's awkward traffic against a new build of the deposit handler before it ships: USD, GBP and EUR accounts and virtual card payments.</p>
      <p className="muted">All accounts and events are invented.</p>

      <section>
        <h2>Build under test</h2>
        {CHECKS.map((c) => (
          <label key={c.key}>
            <input type="checkbox" checked={guard[c.key]} onChange={(e) => setGuard({ ...guard, [c.key]: e.target.checked })} />
            <span><strong>{c.name}</strong><br /><span className="muted">{c.detail}</span></span>
          </label>
        ))}
        <div className="row">
          <button onClick={run} disabled={busy}>{busy ? 'Replaying…' : 'Replay partner traffic'}</button>
        </div>
        {error && <p role="alert">{error}</p>}
      </section>

      {out && (
        <>
          <div className={`banner ${out.ready ? 'ready' : 'blocked'}`} role="status">
            {out.ready
              ? 'Release ready: every balance matches the bank.'
              : `Release blocked: ${out.failed} of ${out.results.length} cases leave a customer with the wrong balance.`}
          </div>
          <section>
            <h2>What each case did to the balance</h2>
            <div className="scroll">
              <table>
                <thead><tr><th>Case</th><th>Partner sent</th><th>Should be</th><th>Build gave</th><th>Result</th></tr></thead>
                <tbody>
                  {out.results.map((r) => (
                    <tr key={r.key}>
                      <td>{r.title}</td>
                      <td>{r.traffic}<br /><span className="muted">{r.outcomes.join(', ')}</span></td>
                      <td className="money">{r.expected}</td>
                      <td className="money">{r.got}</td>
                      <td><span className={`tag ${r.pass ? 'pass' : 'fail'}`}>{r.pass ? 'PASS' : 'FAIL'}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      <section>
        <h2>Recent replays</h2>
        {runs.length === 0 ? <p className="muted">None yet.</p> : (
          <div className="scroll">
            <table>
              <thead><tr><th>Time</th><th>Safeguards on</th><th>Failed cases</th><th>Decision</th></tr></thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.at}>
                    <td>{new Date(r.at).toLocaleTimeString()}</td>
                    <td>{CHECKS.filter((c) => r.guard[c.key]).map((c) => c.name).join(', ') || 'none'}</td>
                    <td>{r.failed}</td>
                    <td><span className={`tag ${r.ready ? 'pass' : 'fail'}`}>{r.ready ? 'READY' : 'BLOCKED'}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section>
        <h2>The partner webhook</h2>
        <p><code>POST /v1/partner/events</code> accepts only events signed with the partner's shared secret.</p>
        <div className="row"><button className="alt" onClick={forge}>Send an unsigned deposit</button></div>
        {forged && <p role="status">{forged}</p>}
      </section>
    </main>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
