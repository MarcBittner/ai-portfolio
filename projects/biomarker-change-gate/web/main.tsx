import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import type { View } from '../src/gate.ts';

type Item = View['items'][number];
const STAGE = { checks: 'needs checks', review: 'in review', canary: 'ready for canary', live: 'live', blocked: 'blocked' };
const pct = (n: number) => `${(n * 100).toFixed(1)}%`;

function App() {
  const [data, setData] = useState<View | null>(null);
  const [sel, setSel] = useState('CHG-101');
  const [who, setWho] = useState('Ana');
  const [error, setError] = useState('');

  const call = async (url: string, body?: object) => {
    const res = await fetch(url, body ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) } : undefined);
    const json = await res.json();
    setError(res.ok ? '' : json.error);
    if (res.ok) setData(json);
  };
  useEffect(() => { void call('/api/state'); }, []);
  if (!data) return <main>Loading…</main>;
  const item = data.items.find(i => i.id === sel)!;
  const act = (action: string, id = sel) => call('/api/act', { id, action, who });

  return (
    <main>
      <h1>Release gate for a home-test results pipeline</h1>
      <p>AI agents and four engineers change how lab values become the results a customer reads. Nothing ships until checks, a second person and a canary agree. All data is invented.</p>
      <div className="bar">
        <label>Acting as <select value={who} onChange={e => setWho(e.target.value)}>{data.engineers.map(e => <option key={e.name}>{e.name}</option>)}</select></label>
        <span className="muted">Caught by checks: {data.caught.checks} · caught by canary: {data.caught.canary} · released: {data.shipped}</span>
        <button onClick={() => { setSel('CHG-101'); void call('/api/reset', {}); }}>Reset sample data</button>
      </div>
      {error && <div className="error" role="alert">{error}</div>}
      <div className="cols">
        <div>
          <div className="card">
            <h2>Changes</h2>
            {data.items.map(i => (
              <button key={i.id} className={`item ${i.id === sel ? 'on' : ''}`} onClick={() => { setSel(i.id); setError(''); }}>
                <strong>{i.id}</strong> <span className={`tag ${i.stage}`}>{STAGE[i.stage]}</span><br />{i.title}
              </button>
            ))}
          </div>
        </div>
        <Detail item={item} act={act} />
      </div>
      <div className="card">
        <h2>Team</h2>
        <div className="scroll"><table>
          <thead><tr><th>Engineer</th><th>Area</th><th>Owns</th><th>Can review</th><th>Clinical sign-off</th></tr></thead>
          <tbody>{data.engineers.map(e => (
            <tr key={e.name}>
              <td>{e.name}</td><td>{e.role}</td><td>{e.owns.join(', ') || '-'}</td><td>{e.waiting.join(', ') || '-'}</td>
              <td>{e.clinical ? 'Yes' : <span className="row">{e.shadows} of {data.shadowsNeeded} shadowed
                <button disabled={e.shadows < data.shadowsNeeded} onClick={() => act('grant', e.name)}>Grant {e.name}</button></span>}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </div>
      <div className="card">
        <h2>Audit log</h2>
        {data.log.length ? data.log.map((l, n) => <p key={n}>{l}</p>) : <p className="muted">Nothing yet.</p>}
      </div>
    </main>
  );
}

function Detail({ item, act }: { item: Item; act: (a: string) => void }) {
  const { report, canary, checks, need } = item;
  return (
    <div className="card">
      <h2>{item.id} {item.title}</h2>
      <p className="muted">{item.author === 'agent' ? `Written by a coding agent, prompted by ${item.owner}` : `Written by ${item.owner}`} · revision {item.rev + 1}: {item.note}</p>
      <h3>1. Spec</h3>
      <p>{item.spec}</p>
      <ul>{item.cases.map(c => <li key={c}>{c}</li>)}</ul>
      <h3>2. Code change</h3>
      <pre>{item.diff.join('\n')}</pre>
      <div className="row">
        <button className="primary" disabled={item.stage !== 'checks'} onClick={() => act('checks')}>Run checks</button>
        {item.canRevise && <button className="primary" onClick={() => act('revise')}>Get agent revision</button>}
      </div>
      {checks && <>
        <h3>3. Checks</h3>
        {checks.map(c => <p key={c.name} className={c.pass ? 'good' : 'bad'}>{c.pass ? 'PASS' : 'FAIL'} {c.name}{c.pass ? '' : ` (expected ${c.want}, got ${c.got})`}</p>)}
      </>}
      {report && <>
        <p><strong>Replay of {report.replayed} past readings:</strong> {report.changed} reported results would change.</p>
        {report.sample.length > 0 && <div className="scroll"><table>
          <thead><tr><th>Sample</th><th>Marker</th><th>Today</th><th>With change</th></tr></thead>
          <tbody>{report.sample.map(c => <tr key={c.sample + c.marker}><td>{c.sample}</td><td>{c.marker}</td><td>{c.before}</td><td>{c.after}</td></tr>)}</tbody>
        </table></div>}
      </>}
      <h3>4. Review</h3>
      <p>{report ? `Needs ${need.count} approval${need.count > 1 ? 's' : ''}${need.clinical ? ', one with clinical sign-off, because customer results change' : ''}. Approved by: ${item.approvals.join(', ') || 'nobody yet'}.` : 'The rule is set by what the replay shows.'}</p>
      <button className="primary" disabled={item.stage !== 'review'} onClick={() => act('approve')}>Approve</button>
      <h3>5. Canary release</h3>
      <button className="primary" disabled={item.stage !== 'canary'} onClick={() => act('canary')}>Release to canary</button>
      {canary && <>
        <p className={canary.rolledBack ? 'bad' : 'good'}><strong>{canary.rolledBack ? 'Rolled back automatically.' : 'Healthy, now live.'}</strong> {canary.rejected} of {canary.received} rows unreadable ({pct(canary.rejectRate)}). Out-of-range rate {pct(canary.flagBefore)} → {pct(canary.flagAfter)}.</p>
        {canary.rejectedRows.length > 0 && <pre>{canary.rejectedRows.join('\n')}</pre>}
      </>}
    </div>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
