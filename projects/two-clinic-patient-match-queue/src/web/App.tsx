import { useCallback, useEffect, useRef, useState } from 'react';
import { act, load, refile, traceOf, type Progress, type State } from './api.js';
import { Fields } from './Fields.js';

const TOUR = [
  { at: 'case', text: 'These two share a name, birth date and street. Press “Not the same” or “Same person”, and the held visits are filed.' },
  { at: 'outage', text: 'Press “Break the chart service”. Three new visits fail and wait longer each time. Then press “Bring it back”.' },
  { at: 'again', text: 'Press “Send it all again”. Every message arrives twice, and the patient and visit counts stay put.' },
  { at: 'loosen', text: 'Choose a looser match rule. You see which two people it would wrongly merge, before anything changes.' },
];

const short = (day: string) => new Date(`${day}T00:00:00Z`).toLocaleDateString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric' });
const STATUS: Record<string, string> = { filed: 'filed', held: 'held for you', stopped: 'stopped', waiting: 'waiting', queued: 'on the queue' };

export function App() {
  const [state, setState] = useState<State>();
  const [loosen, setLoosen] = useState('');
  const [error, setError] = useState('');
  const [working, setWorking] = useState(false);
  const [open, setOpen] = useState<{ source: string; id: string }>();
  const [lines, setLines] = useState<string[]>([]);
  const [step, setStep] = useState<number>();
  const [progress, setProgress] = useState<Progress>();
  const [slow, setSlow] = useState(false);
  const asked = useRef(0);

  const refresh = useCallback(async () => {
    const mine = ++asked.current;
    try {
      const next = await load(loosen, setProgress);
      if (mine !== asked.current) return;
      setState(next);
      if (open) setLines((await traceOf(open.source, open.id)).lines);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [loosen, open]);

  useEffect(() => { void refresh(); }, [refresh]);

  const filing = !state;
  useEffect(() => {
    if (!filing) return setSlow(false);
    const timer = setTimeout(() => setSlow(true), 90_000);
    return () => clearTimeout(timer);
  }, [filing]);

  const busy = !!state && (state.counts.queued > 0 || state.queue.waiting + state.queue.active + state.queue.delayed > 0 || state.chartDown);
  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(() => void refresh(), 800);
    return () => clearInterval(timer);
  }, [busy, refresh]);

  useEffect(() => {
    if (step === undefined) return;
    document.getElementById(TOUR[step].at)?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }, [step]);

  const run = async (path: string, body?: unknown) => {
    setError('');
    setWorking(true);
    try {
      await act(path, body);
    } catch (e) {
      setError((e as Error).message);
    }
    await refresh();
    setWorking(false);
  };

  const restart = async () => {
    setError('');
    setWorking(true);
    try {
      await act('/api/reset');
      refile();
      setState(undefined);
    } catch (e) {
      setError((e as Error).message);
    }
    await refresh();
    setWorking(false);
  };

  if (!state) {
    return (
      <main>
        <h1>Two clinics send records. Whose visit is whose?</h1>
        <p role="status">
          Filing this morning’s messages from two made-up clinics
          {progress ? `: ${progress.done} of ${progress.total} done` : ''}. This page carries on by itself.
        </p>
        {slow && (
          <>
            <p>This is taking longer than usual. The server is busy.</p>
            <button onClick={() => location.reload()}>Try again</button>
          </>
        )}
      </main>
    );
  }

  const { counts, queue } = state;
  const inQueue = queue.waiting + queue.active + queue.delayed;
  const lit = (id: string) => (step !== undefined && TOUR[step].at === id ? 'card lit' : 'card');
  const stillBusy = inQueue > 0;

  return (
    <main className={step === undefined ? '' : 'touring'}>
      <header>
        <h1>Two clinics send records. Whose visit is whose?</h1>
        <p>
          In: {counts.received} messages from two made-up clinics, each in its own format. Out: every visit in the right
          patient chart (one person’s file), or a question for you.
        </p>
      </header>

      <ul className="counts" aria-live="polite">
        <li><b>{counts.filed}</b> filed</li>
        <li className="held"><b>{counts.held}</b> held for you</li>
        <li className="stopped"><b>{counts.stopped}</b> stopped, unreadable</li>
      </ul>
      {error && <p className="error" role="alert">{error}</p>}

      <section id="case" className={lit('case')}>
        {state.case ? (
          <>
            <h2>{state.cases > 1 ? `${state.cases} cases need you. First:` : 'One needs you:'} one person, or two?</h2>
            <Fields fields={state.case.fields} clinics={state.case.records.map((r) => r.clinic.replace(' Clinic', ''))} />
            <p className="rule"><b>Why it is held:</b> {state.case.rule}</p>
            <div className="choose">
              <button disabled={working} onClick={() => run('/api/answer', { ref: state.case!.ref, answer: 'same' })}>Same person</button>
              <button disabled={working} onClick={() => run('/api/answer', { ref: state.case!.ref, answer: 'not_same' })}>Not the same</button>
            </div>
            <p className="small">{state.case.records[1].visits} visits wait for your answer.</p>
          </>
        ) : (
          <>
            <h2>No case is waiting</h2>
            <p>
              {counts.patients} patient charts hold {counts.visits} visits. Your answer is listed under
              “Merged and answered charts”, where you can undo it.
            </p>
          </>
        )}
        {step === undefined && <button className="link" onClick={() => setStep(0)}>Show me around (4 steps)</button>}
      </section>

      <section id="outage" className={lit('outage')}>
        <h2>When the chart service goes down</h2>
        <p>The chart service is where visits are written. This one is our own stand-in, and it switches off for you only.</p>
        <div className="row">
          {state.chartDown
            ? <button disabled={working} onClick={() => run('/api/chart/restore')}>Bring it back</button>
            : <button disabled={working || !state.canBreak || stillBusy} onClick={() => run('/api/chart/break')}>Break the chart service</button>}
          <span className={state.chartDown ? 'down' : 'up'}>{state.chartDown ? 'off' : 'running'}</span>
        </div>
        {!state.canBreak && !state.chartDown && <p className="small">All the extra visits have arrived. Reset the sample data to break it again.</p>}
        {state.canBreak && !state.chartDown && stillBusy && <p className="small">Wait until the queue is empty.</p>}
        <dl className="queue">
          <div><dt>In the queue</dt><dd>{inQueue}</dd></div>
          <div><dt>Waiting to retry</dt><dd>{queue.delayed}</dd></div>
          <div><dt>Oldest waiting</dt><dd>{queue.oldestSeconds} s</dd></div>
          <div><dt>Failed for good</dt><dd>{queue.failed}</dd></div>
        </dl>
        <ul className="jobs">
          {queue.jobs.map((j) => (
            <li key={`${j.source}/${j.id}`} className={j.state === 'failed' ? 'final' : ''}>
              <button className="link" onClick={() => setOpen(j)}>{j.id}</button>
              {' '}{j.clinic}: {j.error}. {j.state === 'failed'
                ? 'No more tries.'
                : `Try ${j.tries} of ${j.maxTries} failed, then a ${j.waitSeconds} s wait.`}
            </li>
          ))}
        </ul>
      </section>

      <section id="again" className={lit('again')}>
        <h2>When a clinic sends everything twice</h2>
        <div className="row">
          <button disabled={working || stillBusy} onClick={() => run('/api/resend')}>Send it all again</button>
          {stillBusy && <span className="small">Wait until the queue is empty.</span>}
        </div>
        {state.resend && (
          <p className="proof" role="status">
            {state.resend.delivered} messages arrived again. Patients: {state.resend.before.patients} before, {counts.patients} now.
            Visits: {state.resend.before.visits} before, {counts.visits} now.
            {!stillBusy && state.resend.before.patients === counts.patients && state.resend.before.visits === counts.visits && ' Nothing was doubled.'}
          </p>
        )}
      </section>

      <section id="loosen" className={lit('loosen')}>
        <h2>What a looser match rule would do</h2>
        <label htmlFor="rule">Loosen one rule</label>
        <select id="rule" value={loosen} onChange={(e) => { setError(''); setLoosen(e.target.value); }}>
          <option value="">Keep the written rules</option>
          {state.loosenings.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
        </select>
        {loosen && state.proposals.length === 0 && state.merges.filter((m) => m.by === 'loosened rule').map((m) => (
          <div className="proposal" role="status" key={m.link}>
            <p><b>Merged:</b> {m.records.map((r) => `${r.name} (${r.clinic})`).join(' and ')} now share one chart.</p>
            <button disabled={working} onClick={() => run('/api/undo', { link: m.link })}>Take apart</button>
          </div>
        ))}
        {loosen && state.proposals.length === 0 && !state.merges.some((m) => m.by === 'loosened rule') && <p className="small">This rule has nothing left to merge.</p>}
        {state.proposals.map((p, i) => (
          <div key={i} className="proposal">
            <p>
              <b>Held back:</b> it would merge {p.records[0].name} ({p.records[0].clinic}) with {p.records[1].name} ({p.records[1].clinic}).
              {p.wrong && ' In this made-up data these are two different people.'}
            </p>
            <Fields fields={p.fields} clinics={p.records.map((r) => r.clinic.replace(' Clinic', ''))} />
          </div>
        ))}
        {state.proposals.length > 0 && (
          <button disabled={working} onClick={() => run('/api/loosened', { rule: loosen })}>Merge anyway</button>
        )}
      </section>

      <section className="card">
        <h2>Merged and answered charts</h2>
        <ul className="charts">
          {state.merges.map((m) => (
            <li key={m.link}>
              <div className="row spread">
                <b>{m.name}</b>
                <button className="small-button" disabled={working} onClick={() => run('/api/undo', { link: m.link })}>
                  {m.records.length > 1 ? 'Take apart' : 'Undo my answer'}
                </button>
              </div>
              <p className="small">
                {m.records.map((r) => `${r.clinic}: ${r.name}`).join(' + ')}. Made by {m.by === 'rule' ? 'a written rule' : m.by === 'person' ? 'your answer' : 'a loosened rule'}: {m.rule}
              </p>
              <p className="small">Visits: {m.visits.map((v) => `${short(v.day)} ${v.reason}`).join(', ') || 'none'}</p>
            </li>
          ))}
        </ul>
      </section>

      <section className="card">
        <h2>Every message, from arrival to chart</h2>
        <p className="small">
          {counts.received} messages, {counts.patients} patient charts, {counts.visits} visits filed. Press a message number to read its log.
        </p>
        <div className="scroll tall">
          <table>
            <thead><tr><th>Message</th><th>What</th><th>State</th></tr></thead>
            <tbody>
              {state.messages.map((m) => (
                <tr key={`${m.source}/${m.id}`}>
                  <td><button className="link" onClick={() => { setLines([]); setOpen({ source: m.source, id: m.id }); }}>{m.id}</button></td>
                  <td>{m.what}{m.note && <span className="note">{m.note}</span>}</td>
                  <td><span className={`tag ${m.status}`}>{STATUS[m.status]}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {open && (
          <div className="log" role="region" aria-label={`Log of ${open.id}`}>
            <div className="row spread">
              <b>Log of {open.id}</b>
              <button className="small-button" onClick={() => setOpen(undefined)}>Close</button>
            </div>
            <ol>{lines.map((l, i) => <li key={i}>{l}</li>)}</ol>
          </div>
        )}
      </section>

      <footer>
        <button disabled={working} onClick={() => { setLoosen(''); setOpen(undefined); setStep(undefined); setProgress(undefined); void restart(); }}>Reset sample data</button>
        <p className="small">All clinics, patients and visits are made up.</p>
      </footer>

      {step !== undefined && (
        <aside className="tour" role="dialog" aria-label="Tour">
          <p><b>Step {step + 1} of {TOUR.length}.</b> {TOUR[step].text}</p>
          <div className="row spread">
            <button className="small-button" onClick={() => setStep(undefined)}>Close</button>
            <button onClick={() => setStep(step + 1 < TOUR.length ? step + 1 : undefined)}>{step + 1 < TOUR.length ? 'Next' : 'Done'}</button>
          </div>
        </aside>
      )}
    </main>
  );
}
