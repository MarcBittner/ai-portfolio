import { useCallback, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import type { Snapshot } from '../shared/types';
import { CoachScreen } from '../mobile/CoachScreen';
import { call, loadState, transport } from './api';
import { CoachConsole } from './CoachConsole';
import { OnCall } from './OnCall';

function App() {
  const [state, setState] = useState<Snapshot | null>(null);
  const [tab, setTab] = useState<'coach' | 'oncall'>('coach');
  const [run, setRun] = useState(0);
  const [error, setError] = useState('');

  const refresh = useCallback(() => {
    loadState().then(setState, () => setError('Cannot reach the server.'));
  }, []);
  useEffect(refresh, [refresh]);

  async function act(path: string, body: unknown) {
    try {
      await call(path, body);
      setError('');
    } catch (e) {
      setError((e as Error).message);
    }
    refresh();
  }

  if (!state) return <main><p>{error || 'Loading…'}</p></main>;
  const waiting = state.requests.filter((r) => !r.reply).length;
  return (
    <main>
      <header>
        <h1>Youth coach connect</h1>
        <p>A young person asks for a coach from their phone. The request must arrive once, even on a bad signal or a bad release. All data is invented.</p>
        <button onClick={() => act('/api/reset', {}).then(() => setRun(run + 1))}>Reset demo</button>
      </header>
      {error && <p className="banner bad" role="alert">{error}</p>}
      <div className="layout">
        <section aria-label="Young person's phone">
          <h2>Young person · React Native screen</h2>
          <CoachScreen key={run} send={transport} requests={state.requests} onChange={refresh} />
        </section>
        <section aria-label="Staff web app" className="staff">
          <h2>Staff · React web app</h2>
          <nav>
            <button aria-pressed={tab === 'coach'} onClick={() => setTab('coach')}>Coach queue ({waiting})</button>
            <button aria-pressed={tab === 'oncall'} onClick={() => setTab('oncall')}>
              On-call{state.health.alert ? ' (alert)' : ''}
            </button>
          </nav>
          {tab === 'coach' ? (
            <CoachConsole key={run} requests={state.requests} onReply={(id, text) => act(`/api/requests/${id}/reply`, { text })} />
          ) : (
            <OnCall health={state.health} onRelease={(release) => act('/api/release', { release })} />
          )}
        </section>
      </div>
    </main>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
