import { useEffect, useState, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';
import type { view } from '../src/server.js';

type State = ReturnType<typeof view>;
const SYSTEMS = { membership: 'Member system', crm: 'CRM', email: 'Marketing email', data: 'Data platform' } as const;
const TABS = ['Handoffs', 'Rules from Marketing', 'Questions for Marketing', 'Data completeness'] as const;
const EXAMPLE = 'Send renewal reminders at 90, 30 and 7 days. Give credential holders 10 percent off renewal.';
const QUESTIONS = {
  lapsedExam: {
    text: 'A member whose membership lapsed passed an exam. Do we grant the credential?',
    options: [['certify', 'Grant it now'], ['require_renewal', 'Only after they renew']],
  },
  doubleRenewal: {
    text: 'A member paid renewal again for a term that is already paid. What happens to the money?',
    options: [['extend', 'Add another year'], ['refund', 'Refund it']],
  },
} as const;

const workspace = localStorage.getItem('workspace') ?? crypto.randomUUID();
localStorage.setItem('workspace', workspace);

function Table({ head, rows, empty }: { head: string[]; rows: ReactNode[][]; empty: string }) {
  if (!rows.length) return <p className="empty">{empty}</p>;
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
  const [state, setState] = useState<State | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]>('Handoffs');
  const [request, setRequest] = useState(EXAMPLE);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function call(path: string, payload?: unknown) {
    setBusy(true);
    setError('');
    try {
      const res = await fetch(path, {
        method: payload === undefined ? 'GET' : 'POST',
        headers: { 'x-workspace': workspace, 'content-type': 'application/json' },
        body: payload === undefined ? undefined : JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) setError(data.error ?? 'The request failed.');
      else setState(data);
    } catch {
      setError('The server did not answer. Try again in a few seconds.');
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => { void call('/api/state'); }, []);

  if (!state) return <main><p>{error || 'Loading…'}</p></main>;
  const waiting = state.members.filter((m) => m.waiting.length).length;
  const asks = state.held.filter((h) => h.reason !== 'no_member');
  const active = state.members.filter((m) => m.status === 'active').length;

  return (
    <main>
      <header>
        <h1>Membership Handoff Desk</h1>
        <p>A member buys online, passes an exam, comes up for renewal. This desk shows where a handoff between systems was dropped, doubled or waiting on a business rule.</p>
        <p className="invented">All members, events and prices are invented.</p>
      </header>

      <section className="stats">
        <div><b>{active}</b>active members</div>
        <div className={waiting ? 'bad' : ''}><b>{waiting}</b>members stuck</div>
        <div className={asks.length ? 'warn' : ''}><b>{asks.length}</b>questions for Marketing</div>
        <div className={state.completeness.gaps.length ? 'bad' : ''}><b>{state.completeness.gaps.length}</b>records missing downstream</div>
      </section>

      <nav>
        {TABS.map((t) => <button key={t} className={t === tab ? 'on' : ''} onClick={() => setTab(t)}>{t}</button>)}
        <button className="reset" onClick={() => { void call('/api/reset', {}); setRequest(EXAMPLE); }}>Reset</button>
      </nav>
      {error && <p className="error" role="alert">{error}</p>}

      {tab === 'Handoffs' && (
        <>
          <section>
            <h2>This morning's traffic</h2>
            <p>Website, store and exam platform send signed webhooks. Break a system first to see what happens.</p>
            <div className="faults">
              {(Object.keys(SYSTEMS) as (keyof typeof SYSTEMS)[]).map((s) => (
                <label key={s}>{SYSTEMS[s]}
                  <select aria-label={SYSTEMS[s]} value={state.faults[s]} onChange={(e) => call('/api/fault', { to: s, fault: e.target.value })}>
                    <option value="ok">working</option>
                    <option value="timeout">timing out</option>
                    <option value="silent_drop">answers OK, saves nothing</option>
                  </select>
                </label>
              ))}
            </div>
            <div className="row">
              <button className="primary" disabled={busy || state.trafficSent} onClick={() => call('/api/traffic', {})}>Send morning traffic</button>
              <button disabled={busy || !state.deliveries.some((d) => d.status === 'retrying')} onClick={() => call('/api/retry', {})}>Run retries</button>
              <button disabled={busy || !state.deliveries.some((d) => d.status === 'dead')} onClick={() => call('/api/replay', {})}>Replay failed</button>
            </div>
          </section>
          <section>
            <h2>Incoming events</h2>
            <Table head={['Event', 'Type', 'Member', 'Result', 'Why']} empty="No events yet. Send the morning traffic."
              rows={state.log.map((l) => [l.event, l.type, l.member, <span className={`tag ${l.outcome}`}>{l.outcome}</span>, l.detail])} />
          </section>
          <section>
            <h2>Members</h2>
            <Table head={['Member', 'Track', 'Status', 'Expires', 'Credential', 'Next notice', 'Renewal price', 'Waiting on']} empty="No members."
              rows={state.members.map((m) => [
                m.id, m.track, <span className={`tag ${m.status.replace(' ', '-')}`}>{m.status}</span>, m.expires ?? '-',
                m.credential ? 'yes' : 'no', m.notice, `$${m.price}${m.refundDue ? ' (refund due)' : ''}`, m.waiting.join(', ') || '-',
              ])} />
          </section>
        </>
      )}

      {tab === 'Rules from Marketing' && (
        <>
          <section>
            <h2>Rules in force</h2>
            <ul>
              <li>Renewal notices at <b>{state.rules.reminderDays.join(', ')}</b> days before expiry</li>
              <li>Grace period after expiry: <b>{state.rules.graceDays}</b> days</li>
              <li>Renewal discount for credential holders: <b>{state.rules.credentialDiscountPct}%</b></li>
              <li>Lapsed member passes an exam: <b>{state.rules.lapsedExam.replace('_', ' ')}</b></li>
              <li>Second renewal for a paid term: <b>{state.rules.doubleRenewal}</b></li>
            </ul>
          </section>
          <section>
            <h2>Change a rule in plain words</h2>
            <textarea aria-label="Request from Marketing" rows={3} maxLength={500} value={request} onChange={(e) => setRequest(e.target.value)} />
            <button className="primary" disabled={busy || !request.trim()} onClick={() => call('/api/draft', { request })}>{busy ? 'Reading…' : 'Preview the change'}</button>
          </section>
          {state.draft && (
            <section>
              <h2>Preview, nothing changed yet</h2>
              <p>Read by: <b>{state.draft.reader}</b></p>
              <ul>{Object.entries(state.draft.patch).map(([k, v]) => <li key={k}><code>{k}</code> becomes <b>{Array.isArray(v) ? v.join(', ') : String(v)}</b></li>)}</ul>
              {state.draft.warnings.map((w) => <p key={w} className="warnline">{w}</p>)}
              {state.draft.questions.map((q) => <p key={q} className="warnline">Ask Marketing: {q}</p>)}
              <Table head={['Member', 'What changes', 'Now', 'After']} empty="No member is affected today."
                rows={state.draft.impact.map((c) => [c.member, c.field, c.before, c.after])} />
              <button className="primary" disabled={busy || !Object.keys(state.draft.patch).length} onClick={() => call('/api/apply', { id: state.draft!.id })}>Apply this change</button>
            </section>
          )}
        </>
      )}

      {tab === 'Questions for Marketing' && (
        <section>
          <h2>Cases no rule covers</h2>
          <p>The event is held and nothing is guessed. Answering sets the rule and releases what was waiting.</p>
          {!asks.length && <p className="empty">Nothing to decide. Send the morning traffic on the Handoffs tab.</p>}
          {asks.map((h) => {
            const q = QUESTIONS[h.reason as keyof typeof QUESTIONS];
            return (
              <article key={h.event.id}>
                <h3>{q.text}</h3>
                <p>{h.event.member}, event {h.event.id} ({h.event.type})</p>
                <div className="row">
                  {q.options.map(([value, label]) => <button key={value} disabled={busy} onClick={() => call('/api/answer', { rule: h.reason, value })}>{label}</button>)}
                </div>
              </article>
            );
          })}
        </section>
      )}

      {tab === 'Data completeness' && (
        <section>
          <h2>What was sent against what arrived</h2>
          <p>This counts the records each system holds, not what the sender was told.</p>
          <Table head={['System', 'Should hold', 'Holds']} empty=""
            rows={state.completeness.rows.map((r) => [SYSTEMS[r.to], r.expected, <span className={r.arrived < r.expected ? 'tag lapsed' : 'tag active'}>{r.arrived}</span>])} />
          <Table head={['System', 'Event', 'Type', 'Member', 'Sender']} empty="Nothing is missing."
            rows={state.completeness.gaps.map((g) => [SYSTEMS[g.to], g.event, g.type, g.member, g.sender])} />
          <button className="primary" disabled={busy || !state.completeness.gaps.length} onClick={() => call('/api/repair', {})}>Resend missing records</button>
          <p className="invented">Set a broken system back to working on the Handoffs tab first.</p>
        </section>
      )}
    </main>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
