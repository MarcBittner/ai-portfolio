import { useCallback, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';

interface Customer { id: string; name: string; rules: string[] }
interface Row { id: string; problems: number; status: string; startsOn: string; daysToStart: number; receivedOn: string; vendor: { name: string; trade: string } }
interface Queue { waiting: number; withProblems: number; startingThisWeek: number; rows: Row[] }
interface Detail extends Row {
  version: number;
  correction: string | null;
  vendor: { name: string; trade: string; broker: string };
  checks: { requirement: string; needed: string; found: string; ok: boolean; fix: string | null }[];
  history: { at: string; text: string }[];
}
interface Speed { plans: { label: string; documentsRead: number; rows: number; millis: number }[]; vendorLookups: number; batchedQueries: number }

const DETAIL = 'id version status problems startsOn daysToStart receivedOn correction vendor{name trade broker} checks{requirement needed found ok fix} history{at text}';
const STATUS: Record<string, string> = { approved: 'Approved', exception: 'Approved by exception', returned: 'Returned to broker' };

async function gql<T>(query: string, variables: object = {}): Promise<T> {
  const res = await fetch('/graphql', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ query, variables }) });
  const out = await res.json();
  if (out.errors?.length) throw new Error(out.errors[0].message);
  return out.data as T;
}

function Result({ row }: { row: Row }) {
  if (row.status !== 'pending') return <span className={`tag ${row.status === 'approved' ? 'good' : 'bad'}`}>{STATUS[row.status]}</span>;
  return row.problems ? (
    <span className="tag bad">{row.problems === 1 ? '1 problem' : `${row.problems} problems`}</span>
  ) : (
    <span className="tag good">All checks pass</span>
  );
}

function Review({ customerId, id, onDone, onClose }: { customerId: string; id: string; onDone: () => void; onClose: () => void }) {
  const [s, setS] = useState<Detail | null>(null);
  const [note, setNote] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    gql<{ submission: Detail }>(`query($c:ID!,$i:ID!){submission(customerId:$c,id:$i){${DETAIL}}}`, { c: customerId, i: id }).then(
      (d) => setS(d.submission),
      (e: Error) => setError(e.message),
    );
  }, [customerId, id]);

  if (!s) return <section className="card">{error || 'Loading…'}</section>;

  const act = async (field: 'approve' | 'returnToBroker', arg: 'reason' | 'note') => {
    setError('');
    try {
      const d = await gql<Record<string, Detail>>(
        `mutation($c:ID!,$i:ID!,$v:Int!,$t:String){${field}(customerId:$c,id:$i,version:$v,${arg}:$t){${DETAIL}}}`,
        { c: customerId, i: id, v: s.version, t: note },
      );
      setS(d[field]!);
      onDone();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <section className="card" id="review">
      <div className="bar">
        <h2>{s.vendor.name}</h2>
        <Result row={s} />
        <button onClick={onClose}>Close</button>
      </div>
      <p className="muted">
        {s.vendor.trade} · sent by {s.vendor.broker} on {s.receivedOn} · due on site {s.startsOn}
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr><th>Requirement</th><th>You require</th><th>The certificate says</th><th>Result</th></tr>
          </thead>
          <tbody>
            {s.checks.map((c) => (
              <tr key={c.requirement} className={c.ok ? '' : 'fail'}>
                <td>{c.requirement}</td>
                <td>{c.needed}</td>
                <td>{c.found}</td>
                <td><span className={`tag ${c.ok ? 'good' : 'bad'}`}>{c.ok ? 'Pass' : 'Fail'}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {s.status === 'pending' && (
        <>
          <h3><label htmlFor="note">Reason or note</label></h3>
          <textarea id="note" rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder={s.problems ? 'Needed to approve despite a failed check' : 'Optional'} />
          <div className="bar">
            <button className="primary" onClick={() => act('approve', 'reason')}>Approve</button>
            <button onClick={() => act('returnToBroker', 'note')}>Return to broker</button>
          </div>
        </>
      )}
      {error && <p className="error" role="alert">{error}</p>}
      {s.correction && (
        <>
          <h3>Correction request for {s.vendor.broker} (not sent: this is a demo)</h3>
          <pre>{s.correction}</pre>
        </>
      )}
      <h3>History</h3>
      <ul>
        {s.history.map((h) => (
          <li key={h.at + h.text}>{new Date(h.at).toLocaleString()}: {h.text}</li>
        ))}
      </ul>
    </section>
  );
}

function App() {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [customerId, setCustomerId] = useState('harbor');
  const [filter, setFilter] = useState('ALL');
  const [queue, setQueue] = useState<Queue | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [speed, setSpeed] = useState<Speed | null>(null);
  const [round, setRound] = useState(0);
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    try {
      const d = await gql<{ queue: Queue }>(
        'query($c:ID!,$f:Filter){queue(customerId:$c,filter:$f){waiting withProblems startingThisWeek rows{id problems status startsOn daysToStart receivedOn vendor{name trade}}}}',
        { c: customerId, f: filter },
      );
      setQueue(d.queue);
      setError('');
    } catch (e) {
      setError((e as Error).message);
    }
  }, [customerId, filter]);

  useEffect(() => { gql<{ customers: Customer[] }>('{customers{id name rules}}').then((d) => setCustomers(d.customers), (e: Error) => setError(e.message)); }, []);
  useEffect(() => { void refresh(); }, [refresh, round]);

  const customer = customers.find((c) => c.id === customerId);

  return (
    <main>
      <h1>Insurance certificate review queue</h1>
      <p className="muted">Each certificate a broker sends is checked against your requirements. You decide what happens next, soonest job first. All data is invented.</p>
      <div className="bar">
        <label htmlFor="customer">Customer</label>
        <select id="customer" value={customerId} onChange={(e) => { setCustomerId(e.target.value); setOpen(null); setSpeed(null); }}>
          {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <button onClick={async () => { await gql('mutation{reset}'); setOpen(null); setSpeed(null); setRound((n) => n + 1); }}>Reset sample data</button>
      </div>
      {customer && (
        <details>
          <summary>What {customer.name} requires</summary>
          <ul>{customer.rules.map((r) => <li key={r}>{r}</li>)}</ul>
        </details>
      )}
      {error && <p className="error" role="alert">{error}</p>}
      {queue && (
        <>
          <div className="stats">
            <div><b>{queue.waiting}</b>waiting for review</div>
            <div><b>{queue.withProblems}</b>with problems</div>
            <div><b>{queue.startingThisWeek}</b>due on site within 7 days</div>
          </div>
          <div className="bar">
            {[['ALL', 'All waiting'], ['PROBLEMS', 'With problems'], ['CLEAN', 'Passing'], ['DECIDED', 'Decided by you']].map(([key, label]) => (
              <button key={key} aria-pressed={filter === key} onClick={() => { setFilter(key!); setOpen(null); }}>{label}</button>
            ))}
          </div>
          {open && <Review key={`${open}-${round}`} customerId={customerId} id={open} onDone={() => void refresh()} onClose={() => setOpen(null)} />}
          <section className="card scroll">
            <table id="queue">
              <thead>
                <tr><th>Vendor</th><th>Due on site</th><th>Automatic check</th><th /></tr>
              </thead>
              <tbody>
                {queue.rows.map((r) => (
                  <tr key={r.id}>
                    <td>{r.vendor.name}<div className="muted">{r.vendor.trade}</div></td>
                    <td>{r.startsOn}<div className="muted">{r.daysToStart === 1 ? 'tomorrow' : r.daysToStart > 0 ? `in ${r.daysToStart} days` : 'past'}</div></td>
                    <td><Result row={r} /></td>
                    <td><button onClick={() => { setOpen(r.id); window.scrollTo({ top: 0, behavior: 'smooth' }); }}>Review</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!queue.rows.length && <p className="muted">Nothing here yet.</p>}
          </section>
        </>
      )}
      <section className="card">
        <h2>How fast the queue loads</h2>
        <p className="muted">Runs the queue query on this database with and without its index, then loads each row's vendor.</p>
        <button onClick={async () => setSpeed((await gql<{ speed: Speed }>('query($c:ID!){speed(customerId:$c){plans{label documentsRead rows millis} vendorLookups batchedQueries}}', { c: customerId })).speed)}>Measure</button>
        {speed && (
          <>
            <div className="scroll">
              <table>
                <thead><tr><th>Query</th><th>Documents read</th><th>Rows returned</th><th>Database ms</th></tr></thead>
                <tbody>
                  {speed.plans.map((p) => <tr key={p.label}><td>{p.label}</td><td>{p.documentsRead.toLocaleString()}</td><td>{p.rows}</td><td>{p.millis}</td></tr>)}
                </tbody>
              </table>
            </div>
            <p>Vendor names for {speed.vendorLookups} rows took {speed.batchedQueries} database {speed.batchedQueries === 1 ? 'query' : 'queries'} instead of {speed.vendorLookups}.</p>
          </>
        )}
      </section>
    </main>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
