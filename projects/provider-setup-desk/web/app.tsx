import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import {
  FAULTS, PAGE_FIELDS, PROVIDERS, UTILITIES, attempt, newWorld, repair, runAll, runnable, submit, summary, validate,
  type Fault, type Job, type Status, type Tenant, type Utility, type World,
} from './engine.ts';

const day = (n: number) => new Date(Date.now() + n * 86400000).toLocaleDateString('en-CA');
const blank = (): Tenant => ({ name: 'Sam Rivera', email: 'sam@example.com', address: '14 Larkspur Way', unit: '2B', date: day(14), services: [...UTILITIES] });
const WORDS: Record<Status, string> = {
  'queued': 'Ready to send', 'done': 'Confirmed', 'retrying': 'Will try again', 'broken': 'Automation broken',
  'needs-person': 'With our team', 'needs-tenant': 'We need your address checked',
};

const TOUR = [
  { at: 's-form', text: '1. The tenant fills in one form. It is pre-filled with a made-up tenant. Press "Set up my utilities".' },
  { at: 's-jobs', text: '2. One job per utility. Press "Run all jobs". Open a job to read every try. The electric reply is lost, and the order is looked up instead of sent again.' },
  { at: 's-ops', text: '3. Switch the role to Operations. The gas provider renamed a field: choose the right one from the recorded page, then run the jobs again.' },
  { at: 's-faults', text: '4. Break things your own way: change what each provider does, then send the form again from the start.' },
];

function App() {
  const [world, setWorld] = useState<World>(() => newWorld());
  const [form, setForm] = useState<Tenant>(blank);
  const [errors, setErrors] = useState<ReturnType<typeof validate>>({});
  const [role, setRole] = useState<'tenant' | 'operations'>('tenant');
  const [picks, setPicks] = useState<Record<string, string>>({});
  const [message, setMessage] = useState('');
  const [step, setStep] = useState(-1);

  useEffect(() => {
    document.body.classList.toggle('tour-open', step >= 0);
    if (step >= 0) document.getElementById(TOUR[step]!.at)?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }, [step]);

  const touring = (id: string) => (step >= 0 && TOUR[step]!.at === id ? 'touring' : '');
  const field = (k: 'name' | 'email' | 'address' | 'unit' | 'date', label: string, type = 'text') => (
    <label>{label}
      <input type={type} value={form[k]} aria-invalid={!!errors[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
      {errors[k] && <span className="bad">{errors[k]}</span>}
    </label>
  );
  const send = () => {
    const found = validate(form, day(0));
    setErrors(found);
    setMessage('');
    if (!Object.keys(found).length) setWorld(submit(world, form));
  };
  const s = summary(world);
  const broken = world.jobs.filter((j) => j.status === 'broken');
  const person = world.jobs.filter((j) => j.status === 'needs-person' || j.status === 'needs-tenant');

  const card = (j: Job) => (
    <div key={j.id} className={`card ${j.status}`} data-job={j.utility}>
      <strong>{j.utility}</strong> · {PROVIDERS[j.utility].name}
      <div><span className={`pill ${j.status}`}>{WORDS[j.status]}</span>{j.confirmation && <> · order {j.confirmation}</>}</div>
      {runnable(j) && <button className="plain" onClick={() => setWorld(attempt(world, j.id))}>Try once</button>}
      <details><summary>Run log ({j.log.length})</summary><ol>{j.log.map((line, i) => <li key={i}>{line}</li>)}</ol></details>
    </div>
  );

  return (
    <>
      <header>
        <h1>Move-in Setup Desk</h1>
        <p>One form from the tenant, one order at each utility, and a clear answer when a provider misbehaves.</p>
        <p className="note">Everything here is made up: tenant, providers, orders and faults. No provider is contacted and no AI model is called. Nothing is saved: a reload starts over.</p>
        <button onClick={() => setStep(0)}>Take the guided tour</button>
      </header>
      <main>
        <label className="role">You are looking as
          <select value={role} onChange={(e) => { setRole(e.target.value as typeof role); setMessage(''); }}>
            <option value="tenant">Tenant</option><option value="operations">Operations</option>
          </select>
        </label>

        <section id="s-form" className={touring('s-form')}><h2>1. Move-in form</h2>
          <div className="row">
            {field('name', 'Full name')}{field('email', 'Email', 'email')}{field('address', 'Street address')}
            {field('unit', 'Unit (optional)')}{field('date', 'Move-in date', 'date')}
          </div>
          <fieldset><legend>Services</legend>
            {UTILITIES.map((u) => (
              <label key={u} className="check"><input type="checkbox" checked={form.services.includes(u)}
                onChange={(e) => setForm({ ...form, services: e.target.checked ? [...form.services, u] : form.services.filter((x) => x !== u) })} /> {u}</label>
            ))}
            {errors.services && <span className="bad">{errors.services}</span>}
          </fieldset>
          <button onClick={send}>Set up my utilities</button>
        </section>

        <section id="s-jobs" className={touring('s-jobs')}><h2>2. Your setup</h2>
          {!s.total ? <p className="note">No jobs yet. Send the form above.</p> : <>
            <p role="status" id="progress">{s.done} of {s.total} confirmed · {s.tries} tries · {s.orders} orders at providers</p>
            <progress max={s.total} value={s.done} aria-label="confirmed utilities" />
            <p><button onClick={() => setWorld(runAll(world))} disabled={!world.jobs.some(runnable)}>Run all jobs</button></p>
            <div className="grid">{world.jobs.map(card)}</div>
          </>}
        </section>

        <section id="s-ops" className={touring('s-ops')}><h2>3. Operations: what keeps failing</h2>
          {role !== 'operations' ? <p className="note">Switch the role above to Operations to see failures and repair automations.</p> : <>
            {!broken.length && !person.length && <p className="note">Nothing needs a person right now.</p>}
            {broken.map((j) => {
              const u = j.utility;
              return (
                <div key={u} className="card broken">
                  <strong>{PROVIDERS[u].name}: date step cannot find "{world.selectors[u]}"</strong>
                  <p>The newest recording of the page has these fields. A choice is replayed on the recording before it is saved.</p>
                  <label>Field for the move-in date
                    <select value={picks[u] ?? ''} onChange={(e) => setPicks({ ...picks, [u]: e.target.value })}>
                      <option value="">Choose a field</option>{PAGE_FIELDS(u).map((f) => <option key={f}>{f}</option>)}
                    </select>
                  </label>
                  <button disabled={!picks[u]} onClick={() => {
                    const r = repair(world, u, picks[u]!, role);
                    setWorld(r.world);
                    setMessage(r.error ?? `Replay passed. ${PROVIDERS[u].name} is repaired: press "Run all jobs".`);
                  }}>Replay and save</button>
                </div>
              );
            })}
            {person.map((j) => (
              <div key={j.id} className="card held">
                <strong>{PROVIDERS[j.utility].name}</strong>: {j.status === 'needs-tenant' ? 'ask the tenant to check the address.' : 'call the provider. Form data is ready below.'}
                <pre>{JSON.stringify({ name: world.tenant?.name, address: world.tenant?.address, unit: world.tenant?.unit, date: world.tenant?.date }, null, 1)}</pre>
              </div>
            ))}
          </>}
          {message && <p role="alert">{message}</p>}
        </section>

        <section id="s-faults" className={touring('s-faults')}><h2>4. Choose how providers behave</h2>
          <div className="row">
            {UTILITIES.map((u: Utility) => (
              <label key={u}>{PROVIDERS[u].name}
                <select value={world.faults[u]} onChange={(e) => setWorld({ ...world, faults: { ...world.faults, [u]: e.target.value as Fault } })}>
                  {Object.entries(FAULTS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </label>
            ))}
          </div>
          <p className="note">A change applies to jobs made after it.</p>
          <button className="plain" onClick={() => { setWorld({ ...newWorld(), faults: world.faults }); setMessage(''); setPicks({}); }}>Start over with these settings</button>
        </section>
      </main>
      {step >= 0 && (
        <aside id="tourbox" aria-live="polite">
          <p>{TOUR[step]!.text}</p>
          <button onClick={() => setStep(step + 1 < TOUR.length ? step + 1 : -1)}>{step + 1 < TOUR.length ? 'Next' : 'Finish'}</button>{' '}
          <button className="plain" onClick={() => setStep(-1)}>Close tour</button>
        </aside>
      )}
    </>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
