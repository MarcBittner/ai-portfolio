import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';

const api = async (path: string, body?: unknown) => {
  const res = await fetch(path, body === undefined ? undefined : { method: 'POST', body: JSON.stringify(body) });
  const json = await res.json();
  if (!res.ok) throw new Error(json.error);
  return json;
};

const TABS = ['Contact flow', 'Phone and agent desktop', 'Reports', 'Queues and routing'];

function Table({ head, rows }: { head: string[]; rows: React.ReactNode[][] }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

function App() {
  const [s, setS] = useState<any>();
  const [tab, setTab] = useState(0);
  const [tests, setTests] = useState<any[]>();
  const [call, setCall] = useState<any>();
  const [form, setForm] = useState({ phone: '+15550100103', language: '1', choice: '1', system: 'up', open: true, flow: 'live' });
  const [wrapped, setWrapped] = useState('');
  const [cfn, setCfn] = useState('');
  const [error, setError] = useState('');

  const run = (fn: () => Promise<void>) => () => { setError(''); fn().catch((e) => setError(e.message)); };
  useEffect(() => { run(async () => setS(await api('/api/state')))(); }, []);
  if (!s) return <main>{error || 'Loading…'}</main>;

  const failed = tests?.filter((t) => !t.pass).length;
  const pop = call?.screenPop;

  return (
    <main>
      <header>
        <h1>Benefits phone line: test a contact flow change before callers get it</h1>
        <p>A state agency's Amazon Connect line for unemployment payments. Version {s.liveVersion} is live. All callers, claims and agents are invented.</p>
        <nav>
          {TABS.map((t, i) => <button key={t} className={i === tab ? 'on' : ''} onClick={() => setTab(i)}>{t}</button>)}
          <button className="quiet" onClick={run(async () => { setS(await api('/api/reset', {})); setTests(undefined); setCall(undefined); setCfn(''); setWrapped(''); })}>Reset demo</button>
        </nav>
      </header>
      {error && <p className="alert" role="alert">{error}</p>}

      {tab === 0 && <>
        <section>
          <h2>{s.published ? `Version ${s.draftVersion} is live` : `Version ${s.draftVersion} is waiting to go live`}</h2>
          <p>It tells callers why a payment is on hold before passing them to a person.</p>
          <div className="row">
            <button className="primary" onClick={run(async () => setTests((await api('/api/test', {})).results))}>Run 9 test calls</button>
            <button disabled={s.published || !tests || failed !== 0} onClick={run(async () => setS(await api('/api/publish', {})))}>Publish version {s.draftVersion}</button>
            {s.canRollback && <button onClick={run(async () => { setS(await api('/api/rollback', {})); setCfn(''); })}>Roll back to version {s.liveVersion - 1}</button>}
          </div>
          {tests && <>
            <p className={failed ? 'alert' : 'good'}>{failed ? `${failed} of ${tests.length} test calls fail. Publishing is blocked.` : `All ${tests.length} test calls pass.`}</p>
            <Table head={['Test call', 'Should be', 'Was', 'Result']} rows={tests.map((t) => [t.name, t.expected, t.got, <b className={t.pass ? 'good' : 'bad'}>{t.pass ? 'Pass' : 'Fail'}</b>])} />
          </>}
        </section>
        <section>
          <h2>Branches you can rewire</h2>
          {s.editable.map((e: any) => (
            <label key={e.block}>
              <span>{e.label}</span>
              <select value={e.value} disabled={s.published} aria-label={e.label}
                onChange={(ev) => { const target = ev.target.value; run(async () => { setS(await api('/api/rewire', { block: e.block, branch: e.branch, target })); setTests(undefined); })(); }}>
                {s.targets.map((t: any) => <option key={t.id} value={t.id}>{t.label}</option>)}
              </select>
            </label>
          ))}
        </section>
        <section>
          <h2>The flow, block by block</h2>
          <Table head={['Block', 'Amazon Connect type', 'Where each branch goes']} rows={s.blocks.map((b: any) => [b.label, <code>{b.type}</code>, <ul>{b.branches.map((x: any, i: number) => <li key={i}><em>{x.on}</em> → {x.to}</li>)}</ul>])} />
          <button onClick={run(async () => setCfn(JSON.stringify(await api('/api/cloudformation'), null, 2)))}>Show CloudFormation for the live version</button>
          {cfn && <pre>{cfn}</pre>}
        </section>
      </>}

      {tab === 1 && <>
        <section>
          <h2>Place a call</h2>
          <div className="row">
            <label><span>Caller</span>
              <select value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })}>
                {s.callers.map((c: any) => <option key={c.phone} value={c.phone}>{c.name}</option>)}
                <option value="+15550100999">Unknown number</option>
              </select></label>
            <label><span>Language key</span>
              <select value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}><option value="1">1 English</option><option value="2">2 Español</option></select></label>
            <label><span>Menu key</span>
              <select value={form.choice} onChange={(e) => setForm({ ...form, choice: e.target.value })}><option value="1">1 Payment status</option><option value="2">2 Speak with a person</option><option value="">Press nothing</option></select></label>
            <label><span>Claims system</span>
              <select value={form.system} onChange={(e) => setForm({ ...form, system: e.target.value })}><option value="up">Working</option><option value="slow">Slow</option><option value="down">Down</option></select></label>
            <label><span>Office</span>
              <select value={String(form.open)} onChange={(e) => setForm({ ...form, open: e.target.value === 'true' })}><option value="true">Open</option><option value="false">Closed</option></select></label>
            <label><span>Flow</span>
              <select value={form.flow} onChange={(e) => setForm({ ...form, flow: e.target.value })}><option value="live">Live (version {s.liveVersion})</option><option value="draft">Waiting change (version {s.draftVersion})</option></select></label>
          </div>
          <button className="primary" onClick={run(async () => { const r = await api('/api/call', form); setCall(r.call); setS(r.state); setWrapped(''); })}>Call</button>
        </section>
        {call && <>
          <section>
            <h2>What the caller heard</h2>
            <ul>{call.heard.map((h: string, i: number) => <li key={i}>{h}</li>)}</ul>
            {call.outcome === 'dropped' && <p className="alert">The call was cut off with no answer and no queue.</p>}
            <h3>Path through version {call.version}</h3>
            <p className="path">{call.path.join(' → ')}</p>
            <h3>Lambda log</h3>
            {call.logs.length ? <ul>{call.logs.map((l: any, i: number) => <li key={i}><code>{l.level}</code> {l.message}</li>)}</ul> : <p>The Lambda was not invoked.</p>}
          </section>
          <section className="ccp">
            <h2>Agent desktop (Contact Control Panel)</h2>
            {!pop ? <p>No agent rings for this call.</p> : <>
              <p><b>{pop.agent}</b> is offered a contact from <b>{pop.queue}</b></p>
              <Table head={['Field', 'Value']} rows={[
                ['Caller', pop.callerName || 'Not identified'], ['Phone', pop.phone], ['Language', pop.language === 'es' ? 'Spanish' : 'English'],
                ['Claim', pop.claimId || 'None'], ['Status', pop.claimStatus.replace('_', ' ') || 'Unknown'], ['Hold reason', pop.holdReason || 'None'],
              ]} />
              {pop.lookupFailed && <p className="alert">The claim lookup failed. Ask the caller for their claim number.</p>}
              {pop.recorded ? <div className="row">
                {s.dispositions.map((d: string) => <button key={d} onClick={run(async () => { setS(await api('/api/wrap', { contactId: pop.contactId, disposition: d })); setWrapped(d); })}>{d}</button>)}
              </div> : <p>This was a test call on the waiting change, so it is not recorded.</p>}
              {wrapped && <p className="good">Contact {pop.contactId} closed as “{wrapped}”. See Reports.</p>}
            </>}
          </section>
        </>}
      </>}

      {tab === 2 && <>
        <section>
          <h2>Queue report</h2>
          <p><b>{s.metrics.contacts}</b> contacts · <b>{s.metrics.selfServicePct}%</b> answered by the phone menu · <b>{s.metrics.cutOff}</b> cut off</p>
          <Table head={['Queue', 'Queued', 'Handled', 'Abandoned', 'Average wait', 'Average handle time']}
            rows={s.metrics.queues.map((q: any) => [q.name, q.queued, q.handled, q.abandoned, `${q.avgQueueSeconds} s`, `${q.avgHandleSeconds} s`])} />
        </section>
        <section>
          <h2>Latest contact records</h2>
          <Table head={['Contact', 'Started (UTC)', 'Flow', 'Language', 'Outcome', 'Agent', 'Wait', 'Wrap-up']}
            rows={s.records.map((r: any) => [r.contactId, r.initiated.slice(0, 16).replace('T', ' '), `v${r.flowVersion}`, r.language, r.abandoned ? 'abandoned in queue' : r.outcome.replace('_', ' '), r.agent ?? '', `${r.queueSeconds} s`, r.disposition ?? ''])} />
        </section>
      </>}

      {tab === 3 && <>
        <section><h2>Queues</h2><Table head={['Queue', 'Maximum contacts']} rows={s.routing.queues.map((q: any) => [q.name, q.maxContacts])} /></section>
        <section><h2>Routing profiles</h2>
          <Table head={['Profile', 'Queues (priority, delay)', 'Agents']} rows={s.routing.profiles.map((p: any) => [p.name,
            <ul>{p.queues.map((q: any) => <li key={q.id}>{s.routing.queues.find((x: any) => x.id === q.id).name}: priority {q.priority}, after {q.delaySeconds} s</li>)}</ul>,
            s.routing.agents.filter((a: any) => a.profile === p.name).map((a: any) => a.name).join(', ')])} />
        </section>
        <section><h2>Quick connects</h2><Table head={['Name', 'Type']} rows={s.routing.quickConnects.map((q: any) => [q.name, q.type])} /></section>
      </>}
    </main>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
