import { useState } from 'react';
import { api, coverageText, when } from './api.js';

export default function Booking({ options }) {
  const [form, setForm] = useState({ memberId: 'MBR-1001', state: 'NY', simulateOutage: false });
  const [prefs, setPrefs] = useState({ concerns: ['Anxiety'], time: 'any', language: 'English' });
  const [check, setCheck] = useState(null);
  const [result, setResult] = useState(null);
  const [booking, setBooking] = useState(null);
  const [sent, setSent] = useState(null);
  const [resent, setResent] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function run(fn) {
    setBusy(true);
    setError('');
    try { await fn(); } catch (e) { setError(e.message); }
    setBusy(false);
  }

  const clear = () => { setResult(null); setBooking(null); setResent(''); };
  const edit = (patch) => { setForm({ ...form, ...patch }); setCheck(null); clear(); };
  const prefer = (patch) => { setPrefs({ ...prefs, ...patch }); clear(); };

  const checkCoverage = () => run(async () => { clear(); setCheck(await api('/api/eligibility', form)); });
  const find = () => run(async () => { clear(); setResult(await api('/api/matches', { checkId: check.id, ...prefs })); });
  const book = (providerId, slotId) => run(async () => {
    const request = [{ checkId: check.id, providerId, slotId }, { 'Idempotency-Key': crypto.randomUUID() }];
    setBooking(await api('/api/bookings', ...request));
    setSent(request);
  });
  const resend = () => run(async () => {
    const again = await api('/api/bookings', ...sent);
    setResent(`Server answered ${again.httpStatus} with the same booking, ${again.id}. No second session was created.`);
  });

  return (
    <>
      <section>
        <h2>1. Coverage</h2>
        <div className="row">
          {options.sampleMembers.map((m) => (
            <button key={m.memberId} className={form.memberId === m.memberId ? 'chip on' : 'chip'} onClick={() => edit({ memberId: m.memberId, state: m.state })}>{m.label}</button>
          ))}
        </div>
        <div className="row">
          <label>Member ID<input value={form.memberId} onChange={(e) => edit({ memberId: e.target.value })} /></label>
          <label>State
            <select value={form.state} onChange={(e) => edit({ state: e.target.value })}>
              {Object.entries(options.states).map(([code, name]) => <option key={code} value={code}>{name}</option>)}
            </select>
          </label>
          <label className="tick"><input type="checkbox" checked={form.simulateOutage} onChange={(e) => edit({ simulateOutage: e.target.checked })} />Simulate insurer outage</label>
          <button className="primary" disabled={busy} onClick={checkCoverage}>Check coverage</button>
        </div>
        {check && <p className={`badge ${check.coverage.status}`}>{coverageText(check.coverage)}</p>}
      </section>

      {check && (
        <section>
          <h2>2. What would you like help with?</h2>
          <div className="row">
            {options.concerns.map((c) => {
              const on = prefs.concerns.includes(c);
              return <button key={c} aria-pressed={on} className={on ? 'chip on' : 'chip'} onClick={() => prefer({ concerns: on ? prefs.concerns.filter((x) => x !== c) : [...prefs.concerns, c] })}>{c}</button>;
            })}
          </div>
          <div className="row">
            <label>Preferred time<select value={prefs.time} onChange={(e) => prefer({ time: e.target.value })}>{options.times.map((t) => <option key={t}>{t}</option>)}</select></label>
            <label>Language<select value={prefs.language} onChange={(e) => prefer({ language: e.target.value })}>{options.languages.map((l) => <option key={l}>{l}</option>)}</select></label>
            <button className="primary" disabled={busy} onClick={find}>Find therapists</button>
          </div>
        </section>
      )}

      {error && <p className="error" role="alert">{error}</p>}

      {booking && (
        <section className="done">
          <h2>Session booked</h2>
          <p><strong>{booking.providerName}</strong>, {when(booking)}. Booking {booking.id}.</p>
          <p>{coverageText(booking.coverage)}</p>
          <button disabled={busy} onClick={resend}>Send the same request again</button>
          {resent && <p>{resent}</p>}
        </section>
      )}

      {result && !booking && (
        <section>
          <h2>3. Pick a time</h2>
          <p className="muted">{result.matches.length} matching. {result.notLicensed} therapists are hidden because they are not licensed in {options.states[check.state]}.</p>
          {!result.matches.length && <p>No one matches yet. Try another language or topic.</p>}
          {result.matches.map((m) => (
            <article key={m.id}>
              <h3>{m.name}, {m.licence}</h3>
              <p className="muted">{m.reasons.join(' · ')}</p>
              <div className="row">{m.slots.map((s) => <button key={s.id} className="slot" disabled={busy} onClick={() => book(m.id, s.id)}>{when(s)}</button>)}</div>
            </article>
          ))}
        </section>
      )}
    </>
  );
}
