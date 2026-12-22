import { useEffect, useState } from 'react';
import { api, coverageText, when } from './api.js';

export default function CareTeam() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const load = () => api('/api/care-team').then(setData).catch((e) => setError(e.message));

  useEffect(() => { load(); }, []);

  async function recheck(id) {
    setError('');
    try { await api(`/api/bookings/${id}/verify`, {}); } catch (e) { setError(e.message); }
    load();
  }

  if (!data) return <p>{error || 'Loading'}</p>;
  return (
    <>
      {error && <p className="error" role="alert">{error}</p>}
      <section>
        <h2>Booked sessions</h2>
        {!data.bookings.length && <p>No sessions yet. Book one in Member booking.</p>}
        {data.bookings.map((b) => (
          <article key={b.id}>
            <h3>{b.memberId} with {b.providerName}</h3>
            <p className="muted">{when(b)} · booking {b.id}</p>
            <p className={`badge ${b.coverage.status}`}>{coverageText(b.coverage)}</p>
            {b.coverage.status === 'pending' && <button className="primary" onClick={() => recheck(b.id)}>Re-check coverage</button>}
          </article>
        ))}
      </section>
      <section>
        <h2>Insurer API calls</h2>
        <table>
          <thead><tr><th>Time</th><th>Member</th><th>Attempt</th><th>Result</th><th>Duration</th></tr></thead>
          <tbody>
            {data.calls.map((c, i) => (
              <tr key={i}><td>{new Date(c.at).toLocaleTimeString()}</td><td>{c.memberId}</td><td>{c.attempt}</td><td>{c.result}</td><td>{c.ms} ms</td></tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
